"""Temporary: time of every step of the graph of one packed Apache bug, and a profile. python large_steps.py PACK BUG"""
import cProfile, gc, os, pstats, sys, time
sys.path.insert(0, os.getcwd()); sys.setrecursionlimit(20000)
from benchmarks.defects4j.packs import Packs
from src.javagraph import graph as G
from src.javagraph.project import Project
import src.javagraph.library as L
pack, bug = sys.argv[1:3]
packs = Packs([pack]); parsed = [(path, *packs.parsed(sha)) for path, sha in packs.record(bug)["files"]]
gc.disable()
def step(name, f):
    c = time.process_time(); r = f(); print(f"{name:14s} cpu {time.process_time() - c:6.2f}", flush=True); return r
for n in ("Targets", "Names", "Types", "Calls", "Flows", "Library", "Functions", "Changes"):
    c = getattr(G, n, None)
    if c: setattr(G, n, (lambda c, n: lambda *a: step("  " + n, lambda: c(*a)))(c, n))
old = L.Library.read_calls; L.Library.read_calls = lambda self: step("  read_calls", lambda: old(self))
p = step("project", lambda: Project(parsed)); step("graph", lambda: G.Graph(p)); print("methods", len(p.methods))
if len(sys.argv) > 3: pr = cProfile.Profile(); p = Project(parsed); pr.enable(); G.Graph(p); pr.disable(); pstats.Stats(pr).sort_stats("tottime").print_stats(25)
