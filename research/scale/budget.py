"""How many methods must be read without the graph to cover as many causes as with it. Descriptive, from stored ranks.

python budget.py --ranks results/ranks-sealed-beyond.csv.gz --first flat turn --cases LLM_CASES*.txt
python budget.py --second DIR --first flat-words flat-all --part 3
"""

import argparse
import csv
import gzip
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy import stats

MISS = 10 ** 6


def need(ranks, weight, target):
    """Smallest number of read methods that covers the target weight of bugs."""
    order = np.argsort(ranks, kind="stable")
    total = np.cumsum(weight[order])
    i = np.searchsorted(total, target - 1e-9)
    return float(ranks[order][i]) if i < len(order) and ranks[order][i] < MISS else np.nan


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ranks", type=Path, nargs="*", default=[])
    p.add_argument("--second", type=Path)
    p.add_argument("--part", type=int, nargs="*")
    p.add_argument("--first", nargs=2, required=True, metavar=("WITHOUT", "WITH"))
    p.add_argument("--cases", type=Path, nargs="*")
    p.add_argument("--read", type=int, nargs="+", default=[5, 10, 20, 30, 40, 60, 100])
    p.add_argument("--missed", type=int, help="only bugs without a cause among the first N methods that the model has read")
    p.add_argument("--draws", type=int, default=2000)
    a = p.parse_args()
    keep = {x for f in a.cases for x in f.read_text().split()} if a.cases else None
    ranks, project, found = defaultdict(dict), {}, set()
    for f in a.ranks + (sorted(a.second.rglob("second-*.csv")) if a.second else []):
        with (gzip.open(f, "rt") if f.suffix == ".gz" else f.open()) as h:
            for r in csv.DictReader(h):
                if a.missed and r["variant"] == a.first[0].split("-")[0] + "-read" and r["rank"] and int(r["rank"]) <= a.missed:
                    found.add(r["case"])
                if r["variant"] in a.first and (keep is None or r["case"] in keep) and (not a.part or int(r["part"]) in a.part):
                    ranks[r["variant"]][r["case"]] = int(r["rank"] or MISS)
                    project[r["case"]] = r["project"]
    cases = sorted(set(project) - found)
    project = {c: project[c] for c in cases}
    x, y = (np.array([ranks[v].get(c, MISS) for c in cases]) for v in a.first)
    names, where = np.unique([project[c] for c in cases], return_inverse=True)
    rng = np.random.default_rng(0)
    draws = [np.bincount(rng.integers(0, len(names), len(names)), minlength=len(names))[where].astype(float) for _ in range(a.draws)]
    flips = rng.choice([-1, 1], (20000, len(names)))
    print(f"{len(cases)} bugs, {len(names)} projects; {a.first[1]} against {a.first[0]}")
    for k in a.read:
        one = np.ones(len(cases))
        n = need(x, one, (y <= k).sum())
        ratio = [need(x, w, w[y <= k].sum()) / k for w in draws]
        ratio = np.array([np.inf if np.isnan(r) else r for r in ratio])
        print(f"  read {k:3d}: covers {(y <= k).sum():4d} against {(x <= k).sum():4d}; the same without the graph needs {n:.0f} methods, x{n / k:.2f} "
              f"[{np.quantile(ratio, 0.025):.2f}; {np.quantile(ratio, 0.975):.2f}]", end="")
        by = np.bincount(where, (y <= k).astype(float) - (x <= k), len(names))
        win, loss = int(((y <= k) & (x > k)).sum()), int(((x <= k) & (y > k)).sum())
        print(f"; +{win}/-{loss} p={stats.binomtest(win, win + loss).pvalue if win + loss else 1:.2g}; projects better {(by > 0).sum()}, worse {(by < 0).sum()}, p by project {(np.abs(flips @ by) >= abs(by.sum()) - 1e-9).mean():.2g}")


if __name__ == "__main__":
    main()
