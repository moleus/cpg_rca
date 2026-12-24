"""Choose reports for the language model study: python sample.py --data LABELS --part dev --cases 300 > LLM_CASES.txt

Hard reports with at least one observed method, even over projects, fixed seed.
"""

import argparse
from pathlib import Path

import numpy as np

import evaluate
import train


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, required=True)
    p.add_argument("--part", required=True)
    p.add_argument("--cases", type=int, default=300)
    a = p.parse_args()
    old = train.panel()
    truth = {k: r for k, r in train.labels(a.data, set(train.projects(a.part))).items() if train.eligible(r) and not (a.part == "sealed" and k in old)}
    s = evaluate.strata(truth)
    by = {}
    for k in sorted(truth):
        if "hard, some method seen" in s[k]:
            by.setdefault(truth[k]["project"], []).append(k)
    rng = np.random.default_rng(20261224)
    order = {n: [str(x) for x in rng.permutation(ks)] for n, ks in sorted(by.items())}
    chosen = []
    while len(chosen) < a.cases and any(order.values()):
        for n in order:
            if order[n] and len(chosen) < a.cases:
                chosen.append(order[n].pop())
    print("\n".join(chosen))


if __name__ == "__main__":
    main()
