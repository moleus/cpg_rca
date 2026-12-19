"""Offline cross-checks from public projections. Python standard library only."""

import argparse
import csv
import gzip
import json
import random
from collections import defaultdict
from itertools import groupby
from pathlib import Path

MODES = ["values", "receiver", "wide", "log", "exact", "calls", "backcall", "bothcall"]
SCOPES = ("selected", "production", "all")


def tsv(p):
    with gzip.open(p, "rt", encoding="utf-8") as f:
        yield from csv.DictReader(f, delimiter="\t")


def read(p):
    with p.open() as f:
        return list(csv.DictReader(f))


def place(scores, labels):
    return min(
        (sum(s >= scores[k] for s in scores.values()) for k in labels if k in scores),
        default=0,
    )


def verify(root, label):
    prefix = lambda s: root / (label + "-" + s)
    target = defaultdict(set)
    for row in tsv(prefix("targets.tsv.gz")):
        target[row["issue"]].add(row["method"])
    builds = {(x["issue"], x["scope"]): x for x in read(prefix("build.csv"))}
    ranks = {(x["issue"], x["scope"]): x for x in read(prefix("ranks.csv"))}
    ids = {k for k, _ in builds}
    assert ids == target.keys()
    assert builds.keys() == ranks.keys() == {(k, s) for k in ids for s in SCOPES}
    paths = {}
    for x in tsv(prefix("paths.tsv.gz")):
        k = x["issue"]
        route = json.loads(x["path"])
        assert x["method"] in target[k]
        assert len(route) == int(x["edges"]) + 1 and 2 <= len(route) <= 25
        assert route[-1][1] == "null" and all(h != "null" for _, h in route[:-1])
        q = (k, x["scope"], x["method"], x["mode"])
        assert q not in paths
        paths[q] = int(x["edges"])
    check = set()
    by_scope = defaultdict(list)
    for pair, stream in groupby(
        tsv(prefix("features.tsv.gz")), lambda r: (r["issue"], r["scope"])
    ):
        key, s = pair
        assert pair not in check
        check.add(pair)
        ref = ranks[pair]
        build = builds[pair]
        if s == "all":
            assert (
                build["parsed"] == build["java"]
                and build["manifest"] == build["input_manifest"]
            )
        if s == "production":
            assert build["parsed"] == build["production"]
        assert sum(
            int(build.get("site" + k, 0)) for k in ("Uncertain", "Other", "Source")
        ) == int(build.get("scannedSites", 0))
        assert int(build.get("scannedSites", 0)) + int(build["unvisitedSites"]) == int(
            build["sourceInvocations"]
        )
        assert sum(int(v) for k, v in build.items() if k.startswith("edge_")) == int(
            build["edges"]
        )
        rows = list(stream)
        base = {r["method"]: float(r["initialized"]) for r in rows}
        assert len(rows) == len(base) == int(ref["pool"])
        if s == "selected":
            previous = base
        else:
            assert base == previous
        gold = target[key]
        assert len(gold) == int(ref["gold"]) and len(gold & base.keys()) == int(
            ref["eligible"]
        )
        scores = {"baseline": base}
        for mode in MODES:
            d = {r["method"]: int(r[mode]) for r in rows if int(r[mode]) > 0}
            assert len(d) == int(ref[mode + "_pool"])
            assert len(d.keys() & gold) == int(ref[mode + "_eligible"])
            for name in gold & base.keys():
                assert paths.get((key, s, name, mode)) == d.get(name)
            bonus = [0.32 / (3 + d[k]) if k in d else 0 for k in base]
            scores[mode] = {
                k: v + b for (k, v), b in zip(base.items(), bonus, strict=True)
            }
            if mode == "receiver":
                scores["hard"] = {k: base[k] for k in d}
                random.Random("whole-v1/" + key).shuffle(bonus)
                scores["shuffle"] = {
                    k: v + b for (k, v), b in zip(base.items(), bonus, strict=True)
                }
        for mode, values in scores.items():
            n = place(values, gold)
            assert n == int(ref[mode]), (key, s, mode, n, ref[mode])
            by_scope[s, mode].append(n)
    assert check == builds.keys()
    for r in read(prefix("summary.csv")):
        s = r["scope"]
        mode = r["model"]
        rr = by_scope[s, mode]
        assert len(rr) == int(r["n"]) == len(ids)
        assert sum(1 <= n <= 10 for n in rr) == int(r["top10"])
        assert sum(n == 1 for n in rr) == int(r["first"])
        assert (
            abs(sum(1 / n for n in rr if 1 <= n <= 30) / len(ids) - float(r["mrr30"]))
            < 1e-7
        )
        for other, gain, loss in (
            (by_scope[s, "baseline"], "gain", "loss"),
            (by_scope["selected", mode], "gain_over_selected", "loss_vs_selected"),
        ):
            assert sum(
                1 <= x <= 10 and not 1 <= y <= 10
                for x, y in zip(rr, other, strict=True)
            ) == int(r[gain])
            assert sum(
                1 <= y <= 10 and not 1 <= x <= 10
                for x, y in zip(rr, other, strict=True)
            ) == int(r[loss])
    print(
        "verified",
        label,
        len(ids),
        "cases",
        len(check),
        "builds",
        sum(map(len, by_scope.values())),
        "ranks",
        len(paths),
        "paths",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("label")
    p.add_argument("--root", type=Path, default=Path("results"))
    args = p.parse_args()
    verify(args.root, args.label)
