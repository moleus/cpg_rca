"""Verify whole method orders, remove self evidence and freeze before evaluation."""

import sys
import tempfile
from collections import defaultdict
from pathlib import Path

import numpy as np

from atlas.distance_replay import MASS, SRC, column, measure
from atlas.recurrent_rank import ARMS, cohort, identity
from whole.path_mass import worst
from whole.pm_evaluate import ranks
from whole.pm_seal import BASES, RESULTS, batches, independent_worst
from whole.routes_evaluate import published
from whole.routes_extract import WAVES, keyed, read, sha, write

DEST = RESULTS / "recurrent-transfer"
CHECK = RESULTS / "distance-transfer"


def wave_inputs(wave, inventory, distances, old):
    pins = keyed(Path("results") / f"{wave}-census.csv")
    keys = {k for k, v in inventory.items() if v["wave"] == wave}
    projects = defaultdict(dict)
    names = defaultdict(dict)
    for k, rows in batches(wave, keys.copy()):
        keys.remove(k)
        repo = pins[k]["repo"]
        inv = inventory[k]
        n, pool = int(inv["methods"]), len(rows)
        assert n <= pool == int(inv["pool"])
        assert all(r[1] == str(i) for i, r in enumerate(rows[:n], 1))
        assert sha("".join("\t".join(r[:3]) + "\n" for r in rows).encode()) == inv["order"]
        eligible = np.array([r[1].isdigit() and r[3] == "1" and r[15] == "0" for r in rows])
        assert int(eligible.sum()) == int(inv["eligible"])
        depth = np.full(pool, -1, dtype="<i4")
        depth[:n] = distances[k][0]
        receiver = column(rows, "deep_receiver")
        assert np.array_equal(receiver[:n], distances[k][1])
        remote = eligible & ((depth < 0) | (depth >= 3))
        named = names[repo]
        ids = np.array([named.setdefault(identity(r[2]), len(named)) for r in rows], dtype="<i4")
        order = {m: ranks(old, inv, m)[MASS.index("base")].copy() for m in BASES}
        projects[repo][k] = (ids, receiver > 0, eligible, remote, order)
    assert not keys
    return projects


def predict(inventory, distances, stream):
    earlier = {(r["issue"], r["model"], r["arm"]): r for r in read(CHECK / "receipts.csv")
               if r["arm"] in ("base", "remote")}
    emitted, seen, features = [], set(), {}
    with (SRC / "ranks.xz").open("rb") as old:
        for wave in WAVES[:-1]:
            projects = wave_inputs(wave, inventory, distances, old)
            for repo, group in sorted(projects.items()):
                assert repo not in seen
                seen.add(repo)
                ids, data, eligible, remote = [{k: row[i] for k, row in group.items()} for i in range(4)]
                seeds = {k: int(inventory[k]["order"][:16], 16) for k in group}
                for model in BASES:
                    initial = {k: row[4][model] for k, row in group.items()}
                    for k, measurements, variants in cohort(ids, data, initial, eligible, remote, seeds):
                        base = initial[k]
                        assert tuple(variants) == ARMS
                        features[k, model] = measurements
                        count, mean, other, rare = measurements
                        assert np.all(other <= count) and np.all(mean <= 1_000_000 // 11)
                        digest = sha(np.stack(measurements).astype("<i8").tobytes())
                        for arm, scores in variants.items():
                            pos = worst(scores).astype("<i4")
                            assert np.array_equal(pos, independent_worst(scores))
                            encoded = pos.tobytes()
                            if arm in ("base", "remote"):
                                prev = earlier.pop((k, model, arm))
                                assert prev["order"] == inventory[k]["order"] and prev["ranks"] == sha(encoded)
                            elif len(group) == 1 and arm != "remote_penalty":
                                assert np.array_equal(pos, base)
                            emitted.append({
                                "wave": wave, "issue": k, "repo": repo, "model": model, "arm": arm,
                                "reports": len(group), "pool": len(base), "order": inventory[k]["order"],
                                "offset": stream.tell(), "features": digest,
                                "scores": sha(scores.astype("<i8").tobytes()), "ranks": sha(encoded),
                                "paired": int((count > 0).sum()), "rare": int(rare.sum()),
                                "top": int((pos <= 10).sum()), "entered": int(((pos <= 10) & (base > 10)).sum()),
                            })
                            stream.write(encoded)
        assert not old.read(1)
    assert len(seen) == 46 and len(emitted) == 228 * len(BASES) * len(ARMS) and not earlier
    return emitted, features


def evaluate(receipts, features, stream):
    edits = defaultdict(dict)
    for e in read(CHECK / "edits.csv"):
        key = (e["issue"], e["model"])
        i = int(e["id"]) - 1
        assert i >= 0 and i not in edits[key]
        fields = {name: e[name] for name in ("wave", "issue", "model", "id", "base", "remote")}
        for name, vector in zip(("peers", "exposure", "routes", "rare"), features[key], strict=True):
            fields[name] = int(vector[i])
        edits[key][i] = fields
    assert len(edits) == 456 and sum(map(len, edits.values())) == 2054
    stream.seek(0)
    for r in receipts:
        assert stream.tell() == r["offset"]
        raw = stream.read(4 * r["pool"])
        assert sha(raw) == r["ranks"]
        pos = np.frombuffer(raw, dtype="<i4")
        for i, e in edits[r["issue"], r["model"]].items():
            if r["arm"] in ("base", "remote"):
                assert int(e[r["arm"]]) == pos[i]
            e[r["arm"]] = int(pos[i])
    assert not stream.read(1)
    summary = []
    for r in read(CHECK / "cases.csv"):
        group = edits[r["issue"], r["model"]]
        assert len(group) == int(r["keys"])
        meta = {name: r[name] for name in ("wave", "issue", "repo", "model", "overlap", "keys")}
        best = {a: min(e[a] for e in group.values()) for a in ARMS}
        assert all(best[v] == int(r[v]) for v in ("base", "remote"))
        summary.append({**meta, **best})
    assert len(summary) == 456
    write(DEST / "cases.csv", summary)
    write(DEST / "edits.csv", [r for g in edits.values() for r in g.values()])


def main(lab, scratch, commit=None):
    assert __debug__
    inventory = keyed(SRC / "inventory.csv")
    assert len(inventory) == 228
    distances = measure(Path(lab), inventory)
    with tempfile.TemporaryFile(dir=scratch) as stream:
        receipts, features = predict(inventory, distances, stream)
        if commit is None:
            write(DEST / "receipts.csv", receipts)
        else:
            published(commit, DEST, ("receipts",))
            assert read(DEST / "receipts.csv") == [{k: str(v) for k, v in r.items()} for r in receipts]
            evaluate(receipts, features, distances, stream)


if __name__ == "__main__":
    main(*sys.argv[1:])
