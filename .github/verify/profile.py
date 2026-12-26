"""Temporary: time and memory of every step. python profile.py REPO LOG [STEP to profile]"""
import cProfile, collections, gc, os, pstats, resource, sys, time
sys.path.insert(0, os.getcwd()); gc.disable()
from pathlib import Path
from src.javagraph import graph as G, reading, logs
from src.javagraph.dependence import Dependences
from src.javagraph.pruning import Pruning
from src.javagraph.ranking import Candidates, load_models, scores
from src.javagraph.walk import Walk
repo, log, *what = sys.argv[1:]
def rss():
    for line in open("/proc/self/status"):
        if line.startswith("VmRSS"): return int(line.split()[1]) >> 10
def step(name, f):
    if name in what:
        pr = cProfile.Profile(); pr.enable(); r = f(); pr.disable()
        pstats.Stats(pr).sort_stats("tottime").print_stats(45); return r
    t = time.perf_counter(); c = time.process_time(); r = f(); print(f"{name:14s} wall {time.perf_counter() - t:6.2f} cpu {time.process_time() - c:6.2f} rss {rss()} MB", flush=True); return r
project = step("read", lambda: reading.read_project(repo))
for n in ("Targets", "Names", "Types", "Calls", "Flows", "Library", "Functions", "Changes"):
    c = getattr(G, n); setattr(G, n, (lambda c, n: lambda *a: step("  " + n, lambda: c(*a)))(c, n))
rc = G.Library
import src.javagraph.library as L
old = L.Library.read_calls; L.Library.read_calls = lambda self: step("  read_calls", lambda: old(self))
g = step("graph", lambda: G.Graph(project))
pr = step("pruning", lambda: Pruning(g))
never = [m for m in range(len(project.methods)) if not g.callers.get(m) and not g.groups.of_method.get(m)]
kept = step("may_have_run", lambda: pr.may_have_run(never, ()))
index = logs.LogIndex(project)
records = logs.read_records(open(log)); obs = logs.observe(index, logs.find_failure(records, None))
d = Dependences(g, obs.stack_callers, keep_edges=True)
w = step("walk", lambda: Walk(d, obs.starts)); print("nodes", len(d.nodes), "edges", sum(len(ns) for e in d._edges.values() for _, ns in e[0]), "methods", len(w.cost))
step("walk again", lambda: Walk(d, obs.starts, only=set(range(len(project.methods)))))
print("peak", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss >> 10, "children", resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss >> 10)
kinds, pairs = collections.Counter(n[0] for n in d.nodes), collections.Counter()
for n, x in d._edges.items():
    for _, ns in x[0]:
        for y in ns: pairs[d.nodes[n][0], d.nodes[y][0]] += 1
print(kinds.most_common(12))
for k, v in pairs.most_common(40): print("   ", *k, v)
c = g.changes; sig = collections.Counter(); 
for pl, us in c.uses_of.items(): sig[tuple(u.number for u in us)] += 1
print("uses", len(c.uses), "places", sum(len(u.places) for u in c.uses), "changes", len(c.every), "in uses", sum(len(u.changes) for u in c.uses), "without changes and passed", sum(not (u.changes or u.passed) for u in c.uses))
print("signatures", len(sig), "of places", len(c.uses_of), "pairs in signatures", sum(map(len, sig)), "pairs", sum(len(k) * n for k, n in sig.items()), "largest", sorted((len(k), n) for k, n in sig.items())[-6:])
F = g.functions; q = collections.Counter(tuple(v) for v in F.sets_of.values()); print("lambda sets", len(F.sets_of), "distinct", len(q), "pairs", sum(map(len, F.sets_of.values())), "distinct pairs", sum(map(len, q)))
