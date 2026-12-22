"""Replay full scores on sealed PathMass inputs before joining historical edits."""

import os
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

import numpy as np

from atlas.contrast_rank import orders
from whole.path_mass import CHANNELS, worst
from whole.pm_evaluate import ranks
from whole.pm_seal import (
    ARMS,
    BASES,
    RESULTS,
    WAVES,
    batches,
    independent_worst,
    keyed,
    read,
    sha,
    write,
)
from whole.routes_evaluate import published


def predict(source, root, stream, count):
    inventory = keyed(source / "inventory.csv")
    channels = {(r["issue"], r["channel"]): r for r in read(source / "channels.csv")}
    checks = {(r["issue"], r["model"], r["arm"]): r for r in read(source / "scores.csv")}
    assert len(inventory) == count and len(channels) == count * 3
    runs = []
    with (source / "ranks.xz").open("rb") as old:
        for wave in (*WAVES, "eighteenth"):
            keys = {k for k, r in inventory.items() if r["wave"] == wave}
            if not keys:
                continue
            for key, rows in batches(wave, keys):
                keys.remove(key)
                inv = inventory.pop(key)
                size = int(inv["methods"])
                assert all(row[1] == str(i) for i, row in enumerate(rows[:size], 1))
                assert all(row[1].startswith("u") for row in rows[size:])
                assert inv["order"] == sha("".join("\t".join(r[:3]) + "\n" for r in rows).encode())
                mask = np.array([r[1].isdigit() and r[3] == "1" and r[15] == "0" for r in rows])
                assert len(rows) == int(inv["pool"]) and mask.sum() == int(inv["eligible"])
                with np.load(root / "mass" / (key + ".npz"), allow_pickle=False) as f:
                    q = {c: f[c] for c in CHANNELS}
                for c in CHANNELS:
                    assert channels.pop((key, c))["credit"] == sha(q[c].tobytes())
                for model in BASES:
                    archived = ranks(old, inv, model)
                    base = archived[ARMS.index("base")]
                    assert checks[key, model, "base"]["ranks"] == sha(base.tobytes())
                    for arm, scores in orders(base, mask, q).items():
                        pos = worst(scores).astype("<i4")
                        assert np.array_equal(independent_worst(scores), pos)
                        if arm in ("base", "half"):
                            i = ARMS.index("agreement" if arm == "half" else "base")
                            assert np.array_equal(archived[i], pos)
                        chosen = np.flatnonzero(scores >= 0) if arm not in ("full", "half") else []
                        assert len(chosen) <= 2 and all(mask[i] for i in chosen)
                        entered = int(((base > 10) & (pos <= 10)).sum())
                        if arm not in ("full", "half"):
                            assert entered <= len(chosen)
                        values = pos.tobytes()
                        runs.append({
                            "wave": wave, "issue": key, "model": model, "arm": arm, "pool": len(rows),
                            "methods": size, "offset": stream.tell(), "scores": sha(scores.astype("<f8").tobytes()),
                            "ranks": sha(values), "top10": int((pos <= 10).sum()), "entered": entered,
                            "chosen": " ".join(rows[i][1] for i in chosen),
                        })
                        stream.write(values)
            assert not keys
        assert not old.read(1) and not channels and not inventory and len(runs) == count * 14
    return runs


def join(source, dest, stream, runs):
    labels = defaultdict(dict)
    for r in read(source / "evaluation/edits.csv"):
        key = (r["issue"], r["model"])
        assert r["id"].isdigit() and r["id"] not in labels[key]
        labels[key][r["id"]] = r
    stream.seek(0)
    for run in runs:
        assert stream.tell() == run["offset"]
        data = stream.read(4 * run["pool"])
        assert sha(data) == run["ranks"]
        pos = np.frombuffer(data, dtype="<i4")
        subset = labels[run["issue"], run["model"]]
        assert subset
        for i, row in subset.items():
            assert 0 < int(i) <= run["methods"]
            value = int(pos[int(i) - 1])
            arm = run["arm"]
            if arm in ("base", "half"):
                assert value == int(row["agreement" if arm == "half" else "base"])
            row["new_" + arm] = value
    assert not stream.read(1)
    names = [r["arm"] for r in runs[:7]]
    cases, edits = [], []
    for r in read(source / "evaluation/cases.csv"):
        group = labels[r["issue"], r["model"]]
        subset = [v for v in group.values() if r["view"] == "all" or v["role"] == r["view"]]
        assert len(subset) == int(r["keys"])
        info = {k: r[k] for k in ("wave", "issue", "model", "repo", "overlap")}
        places = {a: min((e["new_" + a] for e in subset), default=0) for a in names}
        assert places["base"] == int(r["base"]) and places["half"] == int(r["agreement"])
        cases.append(dict(**info, view=r["view"], keys=len(subset), **places))
        if r["view"] == "all":
            for e in subset:
                edits.append(dict(**info, id=e["id"], role=e["role"], **{a: e["new_" + a] for a in names}))
    assert len(edits) == sum(map(len, labels.values()))
    write(dest / "cases.csv", cases)
    write(dest / "edits.csv", edits)


def main(group, commit=None):
    assert __debug__ and group in ("dev", "transfer")
    source = RESULTS / ("pm-" + group)
    dest = RESULTS / ("contrast-" + group)
    with tempfile.TemporaryFile(dir=os.environ["PMROOT"]) as stream:
        runs = predict(source, Path(os.environ["PMROOT"]), stream, 14 if group == "dev" else 228)
        if commit is None:
            write(dest / "receipts.csv", runs)
        else:
            published(commit, dest, ("receipts",))
            assert read(dest / "receipts.csv") == [{k: str(v) for k, v in r.items()} for r in runs]
            join(source, dest, stream, runs)


if __name__ == "__main__":
    main(*sys.argv[1:])
