"""Numerical replay of the archived ranking. No sources or graph labels are needed to compile."""

import csv
import gzip
import json
import os
import sys
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

atlas = Path(os.environ["ATLAS"]).resolve()
work = Path(os.environ["RUN"]).resolve()
sys.path.insert(0, str(atlas))
os.chdir(atlas)
from atlas.file_budget import manifests
from atlas.file_context import sources
from atlas.receiver_features import channels
from atlas.receiver_rank import get, scores
from atlas.report import by_key
from atlas.transfer import rank
from atlas.variable_inputs import artifact


def write(name, data):
    raw = json.dumps(
        data, ensure_ascii=False, separators=(",", ":"), sort_keys=True
    ).encode()
    (work / "input" / name).write_bytes(gzip.compress(raw, compresslevel=3, mtime=0))


def prepare():
    rows = by_key("through-eight")
    pairs = {}
    for kind in ("reserve", "next", "fourth", "fifth", "sixth", "seventh", "eighth"):
        for k, r in by_key(kind + "-pairs").items():
            if k in rows:
                assert k not in pairs and r["repo"] == rows[k]["repo"]
                pairs[k] = r
    assert len(rows) == len(pairs) == 341
    inputs = []
    for cohort in ["new", "past"]:
        selected = manifests(
            "eighth-files.tsv" if cohort == "new" else "receiver-files.tsv"
        )
        for key, row in by_key("file-budget-" + cohort).items():
            d = artifact(row, "remote")
            assert d["issue"] == key
            # Public compiler input contains only pre-fix information.
            write(
                key + ".roots.gz",
                {
                    "selected": sorted(selected[key]),
                    "anchors": d["anchors"][:6],
                    "stack": d["stack"][:10],
                },
            )
            inputs.append(
                {
                    "issue": key,
                    "repo": row["repo"],
                    "parent": pairs[key]["parent"],
                    "cohort": cohort,
                    "methods": d["methods"],
                }
            )
    assert len(inputs) == 341 and {i["issue"] for i in inputs} == rows.keys()
    inputs.sort(key=lambda i: (i["cohort"], int(i["methods"]), i["issue"]))
    with (work / "cases.csv").open("w") as f:
        out = csv.DictWriter(f, fieldnames=inputs[0].keys(), lineterminator="\n")
        out.writeheader()
        out.writerows(inputs)
    print("prepared roots", len(inputs), flush=True)
    for cohort in ["past", "new"]:
        known = by_key("file-budget-" + cohort)
        ref = by_key("receivers-development" if cohort == "past" else "receivers-test")
        checked = set()
        for key, names, y, up in sources(cohort, known):
            row = known[key]
            _, _, receiver = get(row)
            v = np.array(
                [receiver["values"].get(k, [0] * len(channels)) for k in names],
                dtype=float,
            ).reshape(-1, len(channels))
            base = scores(up, v)["initialized"]
            truth = artifact(row, "remote")["gold"]
            assert len(names) == len(set(names))
            assert set(names).intersection(truth) == {
                k for k, ok in zip(names, y, strict=True) if ok
            }
            assert rank(up, y) == int(ref[key]["upstream"])
            assert (
                rank(base, y) == int(ref[key]["initialized"]) == int(row["initialized"])
            )
            write(
                key + ".ranking.gz",
                {
                    "names": names,
                    "scores": base.tolist(),
                    "gold": truth,
                    "baseline": rank(base, y),
                    "hypothesis": row["hypothesis"],
                },
            )
            checked.add(key)
        assert checked == known.keys()
        print("verified ranks", cohort, len(checked), flush=True)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        prepare()
