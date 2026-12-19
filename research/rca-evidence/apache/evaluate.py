"""Evaluate saved candidate ranks without Git, Jira or access to the raw logs."""

import csv
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path

from build import write
from trees import cohort, read_tree

METHODS = [
    "name",
    "bm25",
    "directory",
    "mentions",
    "imports",
    "importers",
    "both",
    "rotated",
]


def load(file="ranks.txt", width=len(METHODS)):
    current = None
    for line in open(file):
        if line.startswith("@"):
            if current:
                yield current
            key, n = line[1:].split()
            current = (key, int(n), {})
        else:
            i, named, *ranks = map(int, line.split())
            assert len(ranks) == width
            current[2][i] = (named, *ranks)
    if current:
        yield current


def evaluate(root):
    truth = defaultdict(set)
    for x in csv.DictReader(open("targets.csv")):
        truth[x["issue"]].add(x["path"])
    cases = {r["issue"]: r for r in cohort()}
    out = []
    for key, n, shortlist in load():
        row = cases.pop(key)
        paths = list(read_tree(root, row["parent"]))
        assert n == len(paths) and truth[key].issubset(paths)
        hits = [r for i, r in shortlist.items() if paths[i] in truth[key]]
        out.append(
            dict(
                issue=key,
                repo=row["repo"],
                candidates=n,
                targets=len(truth[key]),
                explicit=int(any(r[0] for r in hits)),
                **{
                    method: min((r[j] for r in hits if r[j]), default=0)
                    for j, method in enumerate(METHODS, 1)
                },
            )
        )
    assert not cases
    write("results.csv", out)


def exact(w, l):
    n = w + l
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(min(w, l) + 1)) / 2**n)


def is_hit(r, k):
    return 0 < int(r[k]) <= 10


def stats(rows, methods):
    for group, subset in [
        ("all", rows),
        ("explicit", [r for r in rows if int(r["explicit"])]),
        ("implicit", [r for r in rows if not int(r["explicit"])]),
    ] + [
        (repo, [r for r in rows if r["repo"] == repo])
        for repo in sorted(set(r["repo"] for r in rows))
    ]:
        print(
            group,
            len(subset),
            "median pool",
            statistics.median(int(r["candidates"]) for r in subset),
        )
        print("method Top1 Top10 MRR30 gained lost exact_p_vs_BM25")
        for k in methods:
            ranks = [int(r[k]) for r in subset]
            w = sum(is_hit(r, k) and not is_hit(r, "bm25") for r in subset)
            l = sum(not is_hit(r, k) and is_hit(r, "bm25") for r in subset)
            print(
                k,
                ranks.count(1),
                sum(0 < v <= 10 for v in ranks),
                round(sum(1 / v for v in ranks if v) / len(ranks), 4),
                w,
                l,
                format(exact(w, l), ".4g"),
            )


if __name__ == "__main__":
    if len(sys.argv) > 1:
        evaluate(Path(sys.argv[1]))
    stats(list(csv.DictReader(open("results.csv"))), METHODS)
