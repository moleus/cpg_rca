"""Explain single bugs: where the true methods sit in the static and in the runtime graph.

Usage: python examples.py <records dir> <ranks.csv> Project-bug [Project-bug ...]
"""

import csv
import gzip
import json
import sys
from pathlib import Path

import numpy as np

import rank as R


def adjacency(edges):
    fwd = {}
    for u, v in edges:
        fwd.setdefault(u, set()).add(v)
    return fwd


def main(records, ranks, *bugs):
    with open(ranks) as fh:
        table = {f"{r['project']}-{r['bug']}": r for r in csv.DictReader(fh)}
    for key in bugs:
        path = next(Path(records).rglob(key + ".json.gz"))
        with gzip.open(path, "rt") as fh:
            rec = json.load(fh)
        methods, n = rec["methods"], len(rec["methods"])
        name = lambda i: f"{methods[i]['cls']}.{methods[i]['name']}"
        frames = {m: p for m, p, _ in reversed(rec["frames"])}
        row = table[key]
        print(f"== {key}: {n} methods, ranks " + " ".join(f"{k}={row[k]}" for k in
              ("flat", "static", "executed", "runtime", "both", "runtime_perm") if k in row))
        print("  triggers", rec["triggers"][:2], "| message", (rec["messages"] or [""])[0][:120].replace("\n", " "))
        print("  frames", [(name(m), p) for m, p, _ in rec["frames"]][:5], "| entry", [name(i) for i in rec["entry"]][:8], len(rec["entry"]))
        for label, edges in (("static", [tuple(e) for e in rec["static"]]),
                             ("runtime", [(u, v) for u, v, _ in rec["runtime"]])):
            seeds = set(frames) | set(rec["entry"])
            dist = R.bfs(adjacency(edges), seeds, n)
            for t in rec["truth"][:3]:
                d = dist[t]
                callers = [(name(u), int(dist[u])) for u, v in edges if v == t]
                print(f"  {label}: {name(t)} dist={int(d)} methods_at_most_that_far={int((dist <= d).sum()) if d < R.FAR else None}"
                      f" callers={len(callers)} nearest={sorted(callers, key=lambda c: c[1])[:3]}")
        for t in rec["truth"][:3]:
            print(f"  normal runs: {name(t)} count,tests={rec['counts'].get(str(t))} of {rec['tests_run']} tests;"
                  f" exits={rec['exits'].get(str(t))}; covered by failing test={rec['failing_covered'].get(str(t))}")


if __name__ == "__main__":
    main(*sys.argv[1:])
