"""Seconds to build the graph and the largest memory so far, bug by bug, in one process. usage: build_time.py <code dir> <packs glob> <bug>..."""
import glob, resource, sys, time
sys.setrecursionlimit(20000)
code, packs, *names = sys.argv[1:]
sys.path[:0] = [code, code + "/../scale"]
import bench
store = bench.Store(glob.glob(packs), 10 ** 9)
store.fresh()
for n in names:
    t = time.time()
    bench.opened(store, n)
    print(f"{n}: built in {time.time() - t:.1f} s, peak {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss >> 10} MB", flush=True)
