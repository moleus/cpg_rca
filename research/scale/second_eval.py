"""Compare the second rankings. python second_eval.py --ranks DIR --labels DIR --base flat-words --show ..."""

import argparse
import csv
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy import stats

import evaluate

MISS = 10 ** 6


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ranks", type=Path, required=True)
    p.add_argument("--part", type=int, nargs="+", required=True)
    p.add_argument("--pairs", nargs="+", default=["flat-words/flat-base", "flat-graph/flat-words", "flat-graph/flat-mixed", "turn-words/turn-base", "turn-graph/turn-words",
                                                   "turn-graph/turn-mixed", "turn-graph/turn-read", "turn-graph/flat-words", "turn-words/flat-words", "turn-read/flat-read"])
    a = p.parse_args()
    ranks, info = defaultdict(dict), {}
    for f in sorted(a.ranks.rglob("second-*.csv")):
        for r in csv.DictReader(f.open()):
            if int(r["part"]) in a.part:
                ranks[r["variant"]][r["case"]] = int(r["rank"]) if r["rank"] else MISS
                info[r["case"]] = (r["project"], float(r["distance"]))
    cases = sorted(info)
    project = {c: info[c][0] for c in cases}
    near = np.array([info[c][1] == 1 for c in cases])
    print(f"{len(cases)} bugs, {len(set(project.values()))} projects, {near.sum()} at distance 1")
    for v, r in ranks.items():
        x = np.array([r[c] for c in cases])
        print(f"{v:12s} " + "  ".join(f"@{k} {(x <= k).sum():4d} ({(near & (x <= k)).sum()}/{(~near & (x <= k)).sum()})" for k in (1, 3, 5, 10, 20, 30)) + f"  MRR {np.where(x < MISS, 1 / x, 0).mean():.3f}")
    for pair in a.pairs:
        v, u = pair.split("/")
        out = []
        for k in (1, 5, 10):
            t = evaluate.paired(ranks[v], ranks[u], cases, project, k)
            out.append(f"@{k} +{t['win']}/-{t['loss']} p={t['p']:.2g} [{100 * t['low']:+.1f}; {100 * t['high']:+.1f}]")
        print(f"{v} vs {u}: " + "  ".join(out))


if __name__ == "__main__":
    main()
