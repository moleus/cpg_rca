"""Paired tests on the published rank tables: what the graph adds when the ranker gets no test names.

python pairs_extra.py > results2/pairs_extra.txt
Exploratory: these pairs were not registered as primary. Interval: bootstrap over projects.
"""

import csv
import random
from math import comb


def mcnemar(a, b):
    n = a + b
    return min(1, 2 * sum(comb(n, i) for i in range(min(a, b) + 1)) / 2 ** n) if n else 1


def rank(row, name):
    return int(float(row[name])) if row[name] else 10 ** 9


def compare(rows, a, b, k):
    x = [(r["project"], rank(r, a) <= k, rank(r, b) <= k) for r in rows]
    win, loss = sum(p and not q for _, p, q in x), sum(q and not p for _, p, q in x)
    names = sorted({p for p, _, _ in x})
    by = {n: [i - j for p, i, j in x if p == n] for n in names}
    random.seed(1)
    boot = []
    for _ in range(3000):
        s = [by[random.choice(names)] for _ in names]
        boot.append(sum(map(sum, s)) / sum(map(len, s)))
    boot.sort()
    better, worse = sum(sum(v) > 0 for v in by.values()), sum(sum(v) < 0 for v in by.values())
    print(f"  top{k} {a} {sum(p for _, p, _ in x)} vs {b} {sum(q for _, _, q in x)} of {len(x)} +{win}/-{loss} p={mcnemar(win, loss):.1e} "
          f"[{100 * boot[75]:+.1f}; {100 * boot[2925]:+.1f}] points, projects {better}-{worse}")


def main():
    first = list(csv.DictReader(open("results/ranks.csv")))
    second = list(csv.DictReader(open("results2/ranks.csv")))
    hard = lambda r: r["hard"] == "1"
    strata = (("all", lambda r: True), ("hard", hard), ("hard, the test does not call the faulty method itself", lambda r: hard(r) and r["truth_in_entry_calls"] == "0"))
    for name, keep in strata:
        rows = [r for r in first if keep(r)]
        print("##", name, len(rows))
        for a, b in (("static_notn", "flat_notn"), ("static_notn", "flat_entry_notn"), ("both_notn", "flat_entry_notn"), ("static", "flat"), ("static", "static_perm")):
            for k in (1, 5, 10):
                compare(rows, a, b, k)
    for name, keep in strata[:2]:
        rows = [r for r in second if keep(r)]
        print("## the executed methods of the failing run are known,", name, len(rows))
        for a, b in (("static_E_notn", "flat_E_notn"), ("static_E_notn", "static_notn"), ("static_E1_order", "static"), ("static_S", "ochiai"), ("static", "ochiai")):
            for k in (1, 5, 10):
                compare(rows, a, b, k)


if __name__ == "__main__":
    main()
