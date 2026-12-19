"""Audit top-30 misses and the incremental value of up to ten additional slots."""

import csv
import sys
from collections import defaultdict
from pathlib import Path

from build import write
from evaluate import exact, load
from trees import cohort, read_tree

METHODS = ["next", "directory", "mentions", "imports", "importers", "both", "rotated"]


def measure(root):
    paths = defaultdict(set)
    for r in csv.DictReader(open("targets.csv")):
        paths[r["issue"]].add(r["path"])
    cases = {r["issue"]: r for r in cohort()}
    base = {r["issue"]: int(r["bm25"]) for r in csv.DictReader(open("results.csv"))}
    initial = {
        key: {i for i, row in ranks.items() if row[2]} for key, _, ranks in load()
    }
    rows = []
    for key, n, short in load("expansion.txt", len(METHODS)):
        x = cases.pop(key)
        assert not initial[key].intersection(short)
        names = list(read_tree(root, x["parent"]))
        assert n == len(names)
        hits = [r for i, r in short.items() if names[i] in paths[key]]
        rows.append(
            dict(
                issue=key,
                repo=x["repo"],
                base=base[key],
                reachable=int(any(r[0] for r in hits)),
                neighbors=sum(r[0] for r in short.values()),
                **{
                    method: int(any(r[j] for r in hits))
                    for j, method in enumerate(METHODS, 1)
                },
            )
        )
    assert not cases
    write("expansion.csv", rows)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        measure(Path(sys.argv[1]))
    rows = list(csv.DictReader(open("expansion.csv")))
    for repo in ["all", *sorted(set(r["repo"] for r in rows))]:
        sample = [r for r in rows if repo == "all" or r["repo"] == repo]
        misses = [r for r in sample if not int(r["base"])]
        print(
            repo,
            len(sample),
            "missed",
            len(misses),
            "reachable",
            sum(int(r["reachable"]) for r in misses),
        )
        for k in METHODS:
            w = sum(int(r[k]) > int(r["next"]) for r in misses)
            l = sum(int(r[k]) < int(r["next"]) for r in misses)
            print(k, sum(int(r[k]) for r in misses), w, l, round(exact(w, l), 5))
