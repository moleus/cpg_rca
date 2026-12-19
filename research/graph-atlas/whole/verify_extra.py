"""Public audit. Uses only committed tables plus the standard library."""

import argparse
import gzip
import hashlib
from collections import Counter, defaultdict
from pathlib import Path

from verify import place, read, tsv


def verify_extra(folder, source, sample=False, methods=None):
    cohort = "past" if sample else "new"
    label = "sample" if sample else "new"

    catalog = {r["issue"]: r for r in read(folder / f"{cohort}-methods/inventory.csv")}
    builds = {r["issue"]: r for r in read(source / f"{label}-extra-build.csv")}
    if sample:
        from sample import ids

        assert set(ids()) == set(builds)
    scores = {}
    targets = defaultdict(set)
    for r in tsv(folder / f"{cohort}-features.tsv.gz"):
        if r["scope"] == "all" and r["issue"] in builds:
            scores.setdefault(r["issue"], {})[r["method"]] = float(r["initialized"])
    for r in tsv(folder / f"{cohort}-targets.tsv.gz"):
        targets[r["issue"]].add(r["method"])
    values = defaultdict(dict)
    for r in tsv(source / f"{label}-extra.tsv.gz"):
        k = r.pop("issue")
        i = int(r.pop("id"))
        assert i not in values[k] and k in builds
        values[k][i] = {name: int(v) for name, v in r.items()}
    models = {r["model"]: r for r in read(source / f"{label}-extra-summary.csv")}
    assert len(models) == 16
    ranks = {
        (r["issue"], r["model"]): r for r in read(source / f"{label}-extra-ranks.csv")
    }
    assert len(ranks) == len(builds) * len(models)
    missing = Counter(r["issue"] for r in tsv(source / f"{label}-missed.tsv.gz"))
    proofs = {}
    for r in tsv(source / f"{label}-balanced.tsv.gz"):
        k = r["issue"]
        i = int(r["id"])
        route = r["route"].split(",")
        assert r["method"] in targets[k]
        assert int(r["distance"]) == values[k][i]["balanced"] == len(route) - 1
        pending = []
        for edge in reversed(route[:-1]):
            _, label, call = edge.split(":")
            if label in ("load", "store"):
                pending = []
            if label == "return":
                pending.append(call)
            if label == "argument" and pending:
                assert call == pending.pop()
        assert (k, i) not in proofs
        proofs[k, i] = r["method"]
    for k, b in builds.items():
        path = (methods if sample else folder / "new-methods") / (k + ".all.tsv.gz")
        assert (
            hashlib.sha256(
                gzip.decompress(path.read_bytes()) if sample else path.read_bytes()
            ).hexdigest()
            == catalog[k]["sha256"]
        )
        assert b["digest"] == catalog[k]["graph"]
        assert int(b["astNodes"]) == int(b["astEdges"]) + int(b["astRoots"])
        assert missing[k] == sum(
            int(b["missed_" + x]) for x in ("source", "other", "unknown")
        )
        names = {}
        distance = defaultdict(dict)
        with gzip.open(path, "rt") as f:
            for line in f:
                if not line.startswith("R\t"):
                    continue
                r = line.rstrip("\n").split("\t")
                i = int(r[1])
                names[i] = r[2]
                for mode, j in [
                    ("values", 10),
                    ("receiver", 12),
                    ("log", 16),
                    ("exact", 18),
                    ("bothcall", 24),
                ]:
                    if int(r[j]) > 0:
                        distance[mode][i] = int(r[j])
                for mode, v in values[k].get(i, {}).items():
                    if v > 0:
                        distance[mode][i] = v
        assert (
            len(names) == int(catalog[k]["methods"])
            and values[k].keys() <= names.keys()
        )
        freq = Counter(names.values())
        for mode in ("values", "receiver", "bothcall"):
            assert {
                i: v for i, v in distance["deep_" + mode].items() if v <= 24
            } == distance[mode]
        assert all(
            0 < distance["receiver"][i] <= v <= 24
            for i, v in distance["balanced"].items()
        )
        for i in distance["balanced"]:
            if names[i] in targets[k] and freq[names[i]] == 1:
                assert proofs.pop((k, i)) == names[i]
        for mode in models:
            x = ranks[k, mode]
            eligible = {
                names[i]: d for i, d in distance[mode].items() if freq[names[i]] == 1
            }
            hits = eligible.keys() & targets[k]
            assert len(eligible) == int(x["reachable"])
            assert len(eligible.keys() & scores[k].keys()) == int(x["pool"])
            assert len(hits) == int(x["targets"]) and len(
                hits & scores[k].keys()
            ) == int(x["eligible"])
            assert min((eligible[q] for q in hits), default=0) == int(x["closest"])
            adjusted = {
                q: v + (0.32 / (3 + eligible[q]) if q in eligible else 0)
                for q, v in scores[k].items()
            }
            assert place(adjusted, targets[k]) == int(x["rank"])
    assert not proofs
    for mode, s in models.items():
        rr = [ranks[k, mode] for k in builds]
        assert len(rr) == int(s["n"])
        assert sum(0 < int(x["rank"]) <= 10 for x in rr) == int(s["top10"])
        assert sum(int(x["targets"]) > 0 for x in rr) == int(s["reached"])
        assert sum(int(x["pool"]) for x in rr) == int(s["pool"])
        assert sum(int(x["reachable"]) for x in rr) == int(s["reachable"])
    print(
        "verified",
        len(builds),
        "graph replays",
        len(ranks),
        "ranks",
        sum(missing.values()),
        "missed sites",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--folder", type=Path, default=Path("results"))
    p.add_argument("--source", type=Path, default=Path("results"))
    p.add_argument("--sample", action="store_true")
    p.add_argument("--methods", type=Path)
    args = p.parse_args()
    verify_extra(args.folder, args.source, args.sample, args.methods)
