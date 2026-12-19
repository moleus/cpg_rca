"""Recompute the overlay ranks from published declaration IDs without a JVM."""

import gzip
from collections import Counter, defaultdict
from pathlib import Path

from inference import save
from verify import read, tsv


def verify(folder):
    modes = ("base", "cell", "handler", "dispatch", "union")
    ranks = {(r["issue"], r["mode"]): r for r in read(folder / "overlay-ranks.csv")}
    values = defaultdict(dict)
    for r in tsv(folder / "overlay-distances.tsv.gz"):
        v = values[r["issue"]]
        i = int(r["id"])
        assert i > 0 and i not in v
        v[i] = tuple(int(r[j]) for j in modes)
        base, *single, both = v[i]
        assert both > 0 and all(q == -1 or q >= both for q in v[i])
        if base > 0:
            assert all(both <= q <= base for q in single)
    prior = defaultdict(dict)
    truth = defaultdict(set)
    for r in tsv(folder / "new-features.tsv.gz"):
        if r["scope"] == "all":
            prior[r["issue"]][r["method"]] = float(r["initialized"])
    for r in tsv(folder / "new-targets.tsv.gz"):
        truth[r["issue"]].add(r["method"])
    builds = {
        r["issue"]: r for r in read(folder / "new-build.csv") if r["scope"] == "all"
    }
    ref = defaultdict(dict)
    for r in tsv(folder / "new-extra.tsv.gz"):
        if int(r["deep_receiver"]) > 0:
            ref[r["issue"]][int(r["id"])] = int(r["deep_receiver"])
    assert (
        len(truth) == 28
        and len(ranks) == 140
        and prior.keys() == builds.keys() == truth.keys()
    )
    for k, target in truth.items():
        names = {}
        with gzip.open(folder / "new-methods" / (k + ".all.tsv.gz"), "rt") as f:
            for line in f:
                if line.startswith("R\t"):
                    _, i, m, _ = line.split("\t", 3)
                    names[int(i)] = m
                elif line.startswith("D\t"):
                    assert line.strip().split("\t")[1] == builds[k]["digest"]
        assert len(names) == int(builds[k]["methods"])
        assert {i: v[0] for i, v in values[k].items() if v[0] > 0} == ref[k]
        counts = Counter(names.values())
        assert all(counts[m] == 1 for m in target)
        for j, mode in enumerate(modes):
            r = ranks[k, mode]
            dist = {
                names[i]: v[j]
                for i, v in values[k].items()
                if v[j] > 0 and counts[names[i]] == 1
            }
            got = target & dist.keys()
            old = prior[k]
            assert len(got) == int(r["targets"]) and len(dist) == int(r["reached"])
            assert len(got & old.keys()) == int(r["eligible_targets"])
            assert len(dist.keys() & old.keys()) == int(r["eligible"])
            assert int(r["closest"]) == min((dist[m] for m in got), default=0)
            pool = counts.copy()
            for m in old:
                pool.setdefault(m, 1)
            assert sum(pool.values()) == int(r["pool"])
            score = {
                m: old.get(m, 0.0) + (0.32 / (3 + dist[m]) if m in dist else 0.0)
                for m in pool
            }
            for universe, col in [
                (Counter(old.keys()), "candidate_rank"),
                (pool, "rank"),
            ]:
                best = max(
                    (score[m] for m in target if m in universe), default=float("inf")
                )
                assert int(r[col]) == sum(
                    n for m, n in universe.items() if score[m] >= best
                )
    out = []
    for mode in modes:
        a = [ranks[k, mode] for k in truth]
        row = {"mode": mode, "reports": len(a)}
        for col in ("reached", "eligible", "targets", "eligible_targets"):
            row[col] = sum(int(r[col]) for r in a)
        for col in ("targets", "eligible_targets"):
            row["cases_" + col] = sum(int(r[col]) > 0 for r in a)
        for col in ("candidate_rank", "rank"):
            pairs = [
                (
                    0 < int(ranks[k, "base"][col]) <= 10,
                    0 < int(ranks[k, mode][col]) <= 10,
                )
                for k in truth
            ]
            row[col + "_top10"] = sum(y for _, y in pairs)
            row[col + "_gain"] = pairs.count((False, True))
            row[col + "_loss"] = pairs.count((True, False))
        out.append(row)
    save(folder / "overlay-summary.csv", out)
    print("verified", len(ranks) * 2, "ranks")


if __name__ == "__main__":
    verify(Path("results"))
