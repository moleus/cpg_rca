"""Reconcile each excerpt projection and compute repository-paired differences."""

import csv
import io
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

from whole.fourteenth_retention import interval
from whole.fourteenth_tables import sign
from .ninth import dest, wave, write_csv
from .ninth_score import details, read_inputs
from .report import by_key
from .sixteenth_excerpt import VIEWS
from .sixteenth_stress import digest, variants

BASE = Path("whole/results/sixteenth")
PATHS = ("values_targets", "receiver_targets", "bothcall_targets")


def index(file):
    with (BASE / file).open() as stream:
        rows = list(csv.DictReader(stream))
    data = {r["issue"]: r for r in rows}
    assert len(rows) == len(data) == 27
    return data


def changed(folder, k, starts, ref, pin, prior, targets):
    meta = json.loads((folder / (k + ".all.json")).read_bytes())
    path = folder / (k + ".all.tsv.gz")
    assert meta["issue"] == k and meta["view"] == folder.name
    assert meta["parent"] == pin["parent"] and meta["manifest"] == pin["java_manifest_sha256"]
    assert meta["roots"] == digest(json.dumps(starts, sort_keys=True).encode())
    assert meta["sha256"] == digest(path.read_bytes()) and meta["digest"] == ref["digest"]
    assert meta["methods"] == int(ref["declarations"])
    for c in ("edges", "nodes", "parsed", "syntax", "diagnostics", "sourceInvocations"):
        assert meta[c] == int(ref[c])
    raw = subprocess.check_output(
        ["perl", "atlas/project_rank.pl", folder, dest / "prior" / k, k, "-", "--intake"],
        text=True,
    )
    (rank,) = csv.DictReader(io.StringIO(raw))
    assert rank["issue"] == k and rank["digest"] == ref["digest"]
    assert all(rank[c] == ref[c] for c in ("pool", "mapped", "initialized", "gold", "unmatched"))
    audit = details(path, meta, prior, targets)
    assert audit["declared_targets"] == int(ref["declared_targets"])
    return dict(**{c: audit[c] for c in PATHS}, supplied=int(rank["supplied"]), stream=meta["sha256"])


def ledger(scratch):
    obs = index("observations.csv")
    audit = index("all-audit.csv")
    eligible = index("eligibility.csv")
    pins = by_key("sixteenth-census")
    with (BASE / "graphs.csv").open() as f:
        graphs = {r["issue"]: r for r in csv.DictReader(f) if r["view"] == "all"}
    assert eligible.keys() == pins.keys() == obs.keys() == audit.keys() == graphs.keys()
    for k, ref in audit.items():
        prior, targets = read_inputs(k, eligible[k])
        original = {c: int(ref[c]) for c in (*PATHS, "supplied")}
        saved = {"all": dict(original, stream=graphs[k]["sha256"])}
        for v, use, starts in variants(k):
            columns = {
                "all": ("anchors", "stack"), "short": ("limit128", "frames5"),
                "first": ("first", "frames1"), "no_stack": ("anchors", None),
                "no_log": (None, "stack"),
            }[v]
            n, m = (int(obs[k][c]) if c else 0 for c in columns)
            assert n == len(starts["anchors"]) and m == len(starts["stack"])
            if use not in saved:
                assert v == use
                saved[v] = changed(scratch / use, k, starts, ref, pins[k], prior, targets)
            data = saved[use]
            yield dict(
                issue=k, repo=ref["repo"], view=v, projection=use, anchors=n, stack=m,
                any_root=int(n + m > 0), **data, hit=int(0 < data["supplied"] <= 10),
            )


def summarize(rows):
    for group in ("intake", "without_jclouds"):
        keep = [r for r in rows if group == "intake" or r["repo"] != "jclouds"]
        index = {(r["view"], r["issue"]): r for r in keep}
        assert len(index) == len(keep)
        baseline = [r for r in keep if r["view"] == "all"]
        sizes = Counter(r["repo"] for r in baseline)
        for v in VIEWS:
            for endpoint in ("any_root", *PATHS, "hit"):
                changes, pairs = Counter(), Counter()
                for r in baseline:
                    other = index[v, r["issue"]]
                    a, b = int(r[endpoint] > 0), int(other[endpoint] > 0)
                    changes[r["repo"]] += b - a
                    pairs[a, b] += 1
                lo, hi = interval(changes, sizes)
                yield dict(
                    group=group, n=len(baseline), repos=len(sizes), view=v, endpoint=endpoint,
                    before=pairs[1, 0] + pairs[1, 1], after=pairs[0, 1] + pairs[1, 1],
                    gain=pairs[0, 1], loss=pairs[1, 0],
                    delta_pp=round(100 * sum(changes.values()) / len(baseline), 3),
                    lo_pp=lo, hi_pp=hi, p_project=sign(changes),
                )


if __name__ == "__main__":
    assert __debug__ and wave == "sixteenth"
    rows = list(ledger(Path(sys.argv[2])))
    assert len(rows) == 27 * (1 + len(VIEWS))
    out = Path(sys.argv[3])
    out.mkdir(exist_ok=True, parents=True)
    write_csv(out / "cases.csv", rows)
    write_csv(out / "paired.csv", list(summarize(rows)))
