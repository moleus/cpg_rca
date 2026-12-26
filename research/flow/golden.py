"""Exact output of the graph on the bugs of QUICK.txt, to rewrite the code without a change of the result.

python golden.py save|check FILE.json FIXTURES.zip ..."""

import hashlib
import json
import os
import sys

os.environ["BENCH_VIEW"] = "line"
sys.setrecursionlimit(20000)

import bench

short = lambda rows: hashlib.sha1(json.dumps(sorted(rows)).encode()).hexdigest()[:16]


def record(store, name):
    from javafacts import M_NAME, M_START
    x = bench.opened(store, name)
    s, g = x.snap, x.graph
    key = lambda m: f"{s.path(m)}:{s.m(m)[M_START]}:{s.m(m)[M_NAME]}"
    calls = [[key(m), i, sorted(key(t) for t in ts)] for m, all_ts in s.targets_of.items() for i, ts in enumerate(all_ts) if ts]
    cost = g.slice(x.starts, x.known, barred=x.barred)
    out = {"methods": s.n, "calls": len(calls), "calls_sha": short(calls), "reached": len(cost), "cost_sha": short([key(m), round(c, 4)] for m, c in cost.items()),
           "forgotten_sha": short([key(m), round(c, 4)] for m, c in g.silent().items())}
    for share in (10, 30):
        kept = bench.pruned(x, share)
        out[f"kept{share}"], out[f"kept{share}_sha"] = len(kept), short(key(m) for m in kept)
    return out


def main():
    command, file, *zips = sys.argv[1:]
    store = bench.Store(zips, 10 ** 9)
    store.fresh()
    names = [n for n in (bench.HERE / "QUICK.txt").read_text().split() if n in store.bugs] or sorted(store.bugs)     # or all that are given
    rows = dict(bench.split(names, 3, lambda n: (n, record(store, n))))
    if command == "save":
        json.dump(rows, open(file, "w"), indent=1, sort_keys=True)
        return print("saved", len(rows))
    old = json.load(open(file))
    bad = [(n, k, old[n][k], v) for n, r in rows.items() for k, v in r.items() if old[n][k] != v]
    print("same" if not bad and len(rows) == len(old) else f"DIFFERENT: {bad[:10]}", len(rows), "bugs")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
