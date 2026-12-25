"""Where the time of building one graph goes. usage: profile_build.py <code dir> <packs glob> <bug>"""
import cProfile, glob, pstats, sys, time
sys.setrecursionlimit(20000)
code, packs, name = sys.argv[1:]
sys.path[:0] = [code, code + "/../scale"]
import bench
store = bench.Store(glob.glob(packs), 10 ** 9)
store.fresh()
profile = cProfile.Profile()
t = time.time()
profile.enable()
x = bench.opened(store, name)
profile.disable()
print(f"{name}: {time.time() - t:.0f} s under the profiler")
stats = pstats.Stats(profile)
stats.sort_stats("tottime").print_stats(20)
stats.sort_stats("cumulative").print_stats(30)
stats.print_callers("holders|library|find_type")
g = x.graph
total = lambda d: (len(d), sum(len(v) for v in d.values()))
for n in ("invocations", "walked", "flows", "held_by", "member_of", "group_callers", "lib", "hidden", "writers", "changed", "passed", "callers", "lambda_params", "type_memo", "implied_memo", "element_memo", "object_memo"):
    v = getattr(g, n, None)
    if isinstance(v, dict):
        print(n, "keys, entries:", total(v) if all(hasattr(e, "__len__") for e in list(v.values())[:100]) else len(v))
    elif v is not None:
        print(n, len(v))
print("groups", len(g.groups), sum(map(len, g.groups)), "targets", sum(len(t) for ts in x.snap.targets_of.values() for t in ts))
