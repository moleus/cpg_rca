"""What a change of the graph does on the bugs of QUICK.txt: targets of every call and the building time, for two versions of the code.

python diffcalls.py dump CODE OUT.json FIXTURES.zip ...     CODE: a folder research/flow of one version
python diffcalls.py show BEFORE.json AFTER.json"""

import collections
import hashlib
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
                rows, memo = {}, {}

                def library(ks):                                 # size and digest of the methods of the groups; a list of them for every call is too long
                    if ks not in memo:
                        members = sorted({key(t) for k in ks for t in g.groups[k]})
                        memo[ks] = len(members), hashlib.sha1(json.dumps(members).encode()).hexdigest()[:8]
                    return memo[ks]
                for m in range(s.n):
                    for i, call in enumerate(s.m(m)[M_CALLS]):
                        ts = s.targets_of.get(m)
                        direct = sorted(key(t) for t in ts[i]) if ts and i < len(ts) else []
                        ks = g.lib.get((m, i), ())
                        if direct or ks:
                            rows[f"{key(m)} -> {call[0]} line {call[2]} #{i}"] = direct, library(ks)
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
            none = [], [0, None]
            old, new = x.get(k, none), y.get(k, none)
            for sign, ts in (("added", set(new[0]) - set(old[0])), ("removed", set(old[0]) - set(new[0]))):
                if ts:
                    row[f"calls with targets {sign}"] += 1
                    row[f"targets {sign}"] += len(ts)
                    examples[sign, n].append(f"{k}  {sorted(ts)[:2]}")
            if old[1][1] != new[1][1] and old[1][0] + new[1][0]:
                row["calls with another library group"] += 1
                row["library methods more or less"] += new[1][0] - old[1][0]
        total += row
        print(n, dict(sorted(row.items())))
    print("all", dict(sorted(total.items())))
    for (sign, n), rows in sorted(examples.items()):
        print(f"## {sign} in {n}: {len(rows)}", *rows[:4], sep="\n   ")


if __name__ == "__main__":
    command, *a = sys.argv[1:]
    dump(a[0], a[1], a[2:]) if command == "dump" else show(*a)
