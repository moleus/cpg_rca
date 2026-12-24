"""Merge several weak sources by reciprocal rank and compare committees of equal size with and without the graph.

python committee.py --input rank.jsonl --answers DIR --without "llm:flat nav-text rank:flat" --with "llm:graph nav-both rank:full"
"""

import argparse
import json
from pathlib import Path

import numpy as np

import evaluate

MISS = 10 ** 6


def orders(rows, folder):
    out = {"rank:" + v: {k: r["tops"][v] for k, r in rows.items()} for v in next(iter(rows.values()))["tops"]}
    for f in sorted(folder.glob("[!.]*.jsonl")):
        xs = [json.loads(x) for x in f.open()]
        if xs and xs[0]["arm"] != "none":
            out["llm:" + f.stem] = {x["case"]: x["order"][:30] for x in xs}
    return out


def merge(lists, k=10, depth=30):
    score = {}
    for w, xs in lists:
        for i, m in enumerate(xs[:depth]):
            score[m] = score.get(m, 0) + w / (k + i + 1)
    return sorted(score, key=lambda m: -score[m])


def rank(order, truth):
    return next((i + 1 for i, m in enumerate(order) if m in truth), MISS)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--answers", type=Path, required=True)
    p.add_argument("--without", required=True)
    p.add_argument("--with", dest="graph", required=True)
    p.add_argument("--k", type=int, default=10)
    a = p.parse_args()
    rows = {r["case"]: r for r in map(json.loads, a.input.open())}
    src = orders(rows, a.answers)
    names = {"without graph": a.without.split(), "with graph": a.graph.split()}
    cases = sorted(k for k in rows if all(k in src[s] for v in names.values() for s in v))
    project = {k: rows[k]["project"] for k in cases}
    for part, keep in (("all", lambda d: True), ("one call", lambda d: d <= 1), ("farther", lambda d: d > 1)):
        cs = [c for c in cases if keep(rows[c]["distance"])]
        ranks = {n: {c: rank(merge([(1.0, src[s][c]) for s in v], a.k), rows[c]["truth"]) for c in cs} for n, v in names.items()}
        print(f"{part}: {len(cs)}")
        for n, r in ranks.items():
            x = np.array([r[c] for c in cs])
            print(f"  {n:14s} top1 {(x <= 1).sum()} top3 {(x <= 3).sum()} top5 {(x <= 5).sum()} top10 {(x <= 10).sum()} listed {(x < MISS).sum()}")
        for k in (1, 3, 5, 10):
            t = evaluate.paired(ranks["with graph"], ranks["without graph"], cs, project, k)
            print(f"    top{k}: +{t['win']}/-{t['loss']} p={t['p']:.2g} [{100 * t['low']:+.1f}; {100 * t['high']:+.1f}] pp")


if __name__ == "__main__":
    main()
