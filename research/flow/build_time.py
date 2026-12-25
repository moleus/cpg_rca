"""Seconds to build the graph of each bug. usage: build_time.py <code dir> <packs glob> <bugs per project>"""
import glob, json, sys, time
sys.setrecursionlimit(20000)
code, packs, per = sys.argv[1:]
sys.path[:0] = [code, code + "/../scale"]
import bench
store = bench.Store(glob.glob(packs), 10 ** 9)
store.fresh()
names, seen = [], {}
for n in sorted(store.bugs):
    project = n.rsplit("-", 1)[0]
    seen[project] = seen.get(project, 0) + 1
    if seen[project] <= int(per):
        names.append(n)
for n in names:
    t = time.time()
    bench.opened(store, n)
    print(n, round(time.time() - t, 1), flush=True)
