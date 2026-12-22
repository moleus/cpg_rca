"""Replay all 228 full rankings before joining labels and distance strata."""

import io
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

import numpy as np

from atlas.distance_rank import ARMS, score
from atlas.graph_ties import ORDERS, PROFILES, contrast, signatures
from whole.choice import HEADER
from whole.path_mass import worst
from whole.pm_evaluate import ranks
from whole.pm_seal import ARMS as MASS
from whole.pm_seal import BASES, RESULTS, batches, independent_worst
from whole.routes_evaluate import published
from whole.routes_extract import OUT, WAVES, keyed, load, read, sha, write

SRC = RESULTS / "pm-transfer"
DEST = RESULTS / "distance-transfer"


def recover(raw, n):
    result = np.full((2, n), -1, dtype="<i4")
    indices = None
    last = count = width = 0
    for b in io.BytesIO(raw):
        if b.startswith(b"R\t"):
            count += 1
            assert int(b.split(b"\t", 2)[1]) == count
        if not b.startswith(b"Z\t"):
            continue
        _, key, values = b.rstrip(b"\n").split(b"\t", 2)
        row = values.split(b"\t")
        if key == b"0":
            assert indices is None and not last and len(set(row)) == len(row)
            width = len(row)
            indices = [row.index(name) for name in (b"deep_bothcall", b"deep_receiver")]
            continue
        assert indices is not None and len(row) == width and last < int(key) <= n
        last = int(key)
        result[:, last - 1] = [int(row[i]) for i in indices]
    assert indices is not None and n == count and not np.any((result < -1) | (result == 0))
    return result


def measure(lab, inventory):
    refs = keyed(OUT / "inventory.csv")
    distances = {}
    for w in WAVES[:-1]:
        keys = {k for k, r in inventory.items() if r["wave"] == w}
        for g, raw in load(lab, None, w, keys.copy()):
            k = g["issue"]
            keys.remove(k)
            ref, inv = refs[k], inventory[k]
            assert g["view"] == "all" and g["sha256"] == ref["compressed"]
            assert g["digest"] == inv["graph"] == ref["graph"]
            assert raw.endswith(b"D\t" + inv["graph"].encode() + b"\n") and sha(raw) == ref["stream"]
            assert int(g["methods"]) == int(inv["methods"]) == int(ref["methods"])
            distances[k] = recover(raw, int(inv["methods"]))
        assert not keys
    assert distances.keys() == inventory.keys()
    return distances


def column(rows, name):
    i = HEADER.index("all_" + name)
    return np.fromiter((int(r[i]) for r in rows), np.int32, count=len(rows))


def predict(inventory, distances, ranks_file):
    ref = keyed(OUT / "inventory.csv")
    known = {(r["issue"], r["model"]): r for r in read(SRC / "scores.csv") if r["arm"] == "base"}
    receipts = []
    features = {}
    with (SRC / "ranks.xz").open("rb") as old:
        for w in WAVES[:-1]:
            keys = {k for k, v in inventory.items() if v["wave"] == w}
            for k, rows in batches(w, keys):
                keys.remove(k)
                inv = inventory[k]
                n, pool = int(inv["methods"]), len(rows)
                assert n <= pool == int(inv["pool"])
                assert all(row[1] == str(i) for i, row in enumerate(rows[:n], 1))
                assert all(row[1].startswith("u") for row in rows[n:])
                assert sha("".join("\t".join(r[:3]) + "\n" for r in rows).encode()) == inv["order"]
                assert sha("".join(r[1]+"\t"+r[2]+"\n" for r in rows[:n]).encode()) == ref[k]["order"]
                assert sha("".join(r[1]+"\t"+r[15]+"\n" for r in rows[:n]).encode()) == ref[k]["roles"]
                eligible = np.array([r[1].isdigit() and r[3] == "1" and r[15] == "0" for r in rows])
                assert int(eligible.sum()) == int(inv["eligible"])

                d = np.full(pool, -1, dtype="<i4")
                d[:n] = distances[k][0]
                receiver = column(rows, "deep_receiver")
                assert np.array_equal(receiver[:n], distances[k][1])
                evidence = (receiver > 0, column(rows, "store") > 0, column(rows, "supply") > 0)
                initial = {m: ranks(old, inv, m)[MASS.index("base")] for m in BASES}
                counts = signatures(rows, d, initial)
                features[k] = ((eligible, *evidence), counts)
                remote = eligible & ((d < 0) | (d >= 3))
                for m in BASES:
                    base = initial[m]
                    assert sha(base.tobytes()) == known.pop((k, m))["ranks"]
                    variants = score(base, eligible, d, *evidence, seed=int(inv["order"][:16], 16))
                    variants.update(contrast(base, counts[PROFILES.index("flow")], eligible, d, evidence[0]))
                    assert tuple(variants) == ARMS + ORDERS
                    for arm, values in variants.items():
                        pos = worst(values).astype("<i4")
                        assert np.array_equal(pos, independent_worst(values))
                        if arm == "base":
                            assert np.array_equal(pos, base)
                        top = pos <= 10
                        receipts.append({
                            "wave": w, "issue": k, "model": m, "arm": arm, "pool": pool, "methods": n,
                            "order": inv["order"], "distance": sha(distances[k].tobytes()),
                            "classes": sha(counts.tobytes()), "offset": ranks_file.tell(), "scores": sha(values.astype("<i8").tobytes()),
                            "ranks": sha(pos.tobytes()), "eligible": int(eligible.sum()), "remote": int(remote.sum()),
                            "reachable": int((eligible & (d >= 3)).sum()), "data": int((remote & evidence[0]).sum()),
                            "writers": int((remote & evidence[1]).sum()), "arguments": int((remote & evidence[2]).sum()),
                            "top": int(top.sum()), "remote_top": int((top & remote).sum()),
                            "entered": int((top & (base > 10)).sum()),
                        })
                        ranks_file.write(pos.tobytes())
            assert not keys
        assert not old.read(1) and not known and len(receipts) == len(inventory)*len(ARMS + ORDERS)*2
    return receipts, features


def evaluate(receipts, features, distances, ranks_file):
    edits = defaultdict(dict)
    expected = {(r["issue"], r["id"]): r for r in read(SRC / "depth.csv") if r["wave"] != "seventeenth"}
    assert len(expected) == 1027
    for e in read(SRC / "evaluation/edits.csv"):
        k, idx, m = e["issue"], e["id"], e["model"]
        i = int(idx) - 1
        check = expected[k, idx]
        assert 0 <= i < distances[k].shape[1]
        assert list(distances[k][:, i]) == [int(check[f]) for f in ("deep_bothcall", "deep_receiver")]
        assert i not in edits[k, m]
        meta = {name: e[name] for name in ("wave", "issue", "model", "id", "base")}
        flags = dict(zip(("is_eligible", "data", "store", "supply"), (int(v[i]) for v in features[k][0]), strict=True))
        edits[k, m][i] = dict(**meta, depth=int(distances[k][0, i]), **flags)
        for profile, count in zip(PROFILES, features[k][1][:, i], strict=True):
            edits[k, m][i]["size_" + profile] = int(count)
    assert len(edits) == 456 and all(sum(len(v) for (k, m), v in edits.items() if m == b) == 1027 for b in BASES)
    ranks_file.seek(0)
    for r in receipts:
        assert r["offset"] == ranks_file.tell()
        data = ranks_file.read(4*r["pool"])
        assert sha(data) == r["ranks"]
        pos = np.frombuffer(data, dtype="<i4")
        for i, e in edits[r["issue"], r["model"]].items():
            if r["arm"] == "base":
                assert int(e["base"]) == pos[i]
            e[r["arm"]] = int(pos[i])
    assert not ranks_file.read(1)
    summary = []
    for r in read(SRC / "evaluation/cases.csv"):
        assert r["view"] == "all"
        group = edits[r["issue"], r["model"]]
        assert len(group) == int(r["keys"])
        meta = {name: r[name] for name in ("wave", "issue", "repo", "model", "overlap", "keys")}
        best = {a: min(e[a] for e in group.values()) for a in ARMS + ORDERS}
        for profile in PROFILES:
            name = "size_" + profile
            best[name] = min(e[name] for e in group.values())
        assert best["base"] == int(r["base"])
        summary.append(dict(**meta, **best))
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
