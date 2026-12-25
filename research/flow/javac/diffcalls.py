"""What a change of the graph does on the bugs of QUICK.txt: targets of every call and the building time, for two versions of the code.

python diffcalls.py dump CODE OUT.json FIXTURES.zip ...     CODE: a folder research/flow of one version
python diffcalls.py show BEFORE.json AFTER.json"""

import collections
import glob
import json
import os
import sys
import tempfile
import time


def dump(code, out, zips):
    os.environ["BENCH_VIEW"] = "line"
    sys.setrecursionlimit(20000)
    sys.path[:0] = [code, code + "/../scale"]
    import bench
    from javafacts import M_CALLS, M_NAME, M_START
    names = open(os.path.join(code, "QUICK.txt")).read().split()
    seconds, bugs = [], {}
    for turn in range(3):
        bench.STATE = bench.Path(tempfile.mkdtemp())                # the parsed files are made again
        store = bench.Store(zips, 10 ** 9)
        store.fresh()
        t = time.process_time()
        for n in names:
            x = bench.opened(store, n)
            if turn == 0:
                s, g = x.snap, x.graph
                key = lambda m: f"{s.path(m)}:{s.m(m)[M_START]}:{s.m(m)[M_NAME]}"
                rows = {}
                for m in range(s.n):
                    for i, call in enumerate(s.m(m)[M_CALLS]):
                        ts = s.targets_of.get(m)
                        direct = sorted(key(t) for t in ts[i]) if ts and i < len(ts) else []
                        group = sorted(key(t) for k in g.lib.get((m, i), ()) for t in g.groups[k])
                        if direct or group:
                            rows[f"{key(m)} -> {call[0]} line {call[2]} #{i}"] = direct, sorted(set(group))
                bugs[n] = rows
        seconds.append(time.process_time() - t)
    json.dump({"seconds": seconds, "bugs": bugs}, open(out, "w"))
    print("building, cpu seconds of 3 turns", [round(x, 1) for x in seconds])


def show(before, after):
    a, b = (json.load(open(p)) for p in (before, after))
    print(f"building time: {min(a['seconds']):.1f} -> {min(b['seconds']):.1f} s ({min(b['seconds']) / min(a['seconds']) - 1:+.1%})")
    total, examples = collections.Counter(), collections.defaultdict(list)
    for n in a["bugs"]:
        x, y = a["bugs"][n], b["bugs"][n]
        row = collections.Counter()
        for k in x.keys() | y.keys():
            for part, what in ((0, "targets"), (1, "library groups")):
                old, new = set(x.get(k, ([], []))[part]), set(y.get(k, ([], []))[part])
                for sign, ts in (("added", new - old), ("removed", old - new)):
                    if ts:
                        row[f"calls with {what} {sign}"] += 1
                        row[f"{what} {sign}"] += len(ts)
                        if part == 0:
                            examples[sign, n].append(f"{k}  {sorted(ts)[:2]}")
        total += row
        print(n, dict(sorted(row.items())))
    print("all", dict(sorted(total.items())))
    for (sign, n), rows in sorted(examples.items()):
        print(f"## {sign} in {n}: {len(rows)}", *rows[:4], sep="\n   ")


if __name__ == "__main__":
    command, *a = sys.argv[1:]
    dump(a[0], a[1], a[2:]) if command == "dump" else show(*a)
