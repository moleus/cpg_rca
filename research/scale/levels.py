"""Return levels of the reading depth: how many methods must be read so that only one incident in N stays unsolved. A miss of the pool is infinite depth.

python levels.py --ranks FILE [FILE ...] --a flat --b turn
"""

import argparse
import csv
import gzip
from pathlib import Path

import numpy as np

import rare

MISS = 10 ** 6


def level(x, share):
    """Smallest depth at which at most this share of the incidents is still unsolved."""
    return np.sort(x)[int(np.ceil(len(x) * (1 - share))) - 1]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ranks", type=Path, nargs="+", required=True)
    p.add_argument("--a", default="flat")
    p.add_argument("--b", default="turn")
    p.add_argument("--cases", type=Path, nargs="*", default=[])
    p.add_argument("--draws", type=int, default=2000)
    a = p.parse_args()
    keep = {x for f in a.cases for x in f.read_text().split()}
    rank, project = {a.a: {}, a.b: {}}, {}
    for f in a.ranks:
        for r in csv.DictReader(gzip.open(f, "rt") if f.suffix == ".gz" else f.open()):
            if r["variant"] in rank and (not keep or r["case"] in keep):
                rank[r["variant"]][r["case"]] = int(r["rank"] or MISS)
                project[r["case"]] = r["project"]
    cases = sorted(project)
    x, y = (np.array([rank[v].get(c, MISS) for c in cases]) for v in (a.a, a.b))
    names, where = np.unique([project[c] for c in cases], return_inverse=True)
    index = [np.flatnonzero(where == i) for i in range(len(names))]
    rng = np.random.default_rng(0)
    draws = [np.concatenate([index[i] for i in rng.integers(0, len(names), len(names))]) for _ in range(a.draws)]
    print(f"{len(cases)} incidents, {len(names)} projects; never found in the pool: {(x == MISS).mean():.1%}")
    for text, share in (("one in 2", 1 / 2), ("two in 5", 2 / 5), ("one in 3", 1 / 3), ("one in 4", 1 / 4)):
        q = np.array([level(y[d], share) / level(x[d], share) for d in draws])
        print(f"  {text}: {level(x, share)} -> {level(y, share)}, ratio {level(y, share) / level(x, share):.2f} [{np.quantile(q, .025):.2f}; {np.quantile(q, .975):.2f}]")
    for k in (10, 30, 100, 300, 1000):
        print(f"  unsolved after {k}: {(x > k).mean():.1%} -> {(y > k).mean():.1%}")
    for k in (10, 30):
        win = np.bincount(where, (y <= k) & (x > k), len(names))
        loss = np.bincount(where, (x <= k) & (y > k), len(names))
        h = rare.hierarchical(win, loss)
        print(f"  when the lists differ at {k} ({int(win.sum() + loss.sum())} incidents, {(win.sum() + loss.sum()) / len(cases):.1%}): the second is right in {h['mean']:.0%} [{h['low']:.0%}; {h['high']:.0%}], P(better) {h['p_better']:.4f}")


if __name__ == "__main__":
    main()
