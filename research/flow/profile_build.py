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
bench.opened(store, name)
profile.disable()
print(f"{name}: {time.time() - t:.0f} s under the profiler")
stats = pstats.Stats(profile)
stats.sort_stats("tottime").print_stats(20)
stats.sort_stats("cumulative").print_stats(30)
stats.print_callers("holders|library|find_type")
