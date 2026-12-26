"""Temporary: the graph and two walks of one packed Apache bug. python measure.py PACK BUG FOLDER OUT [profile]
Prints time and memory, OUT gets everything that the graph gives: the same file before and after a change means the same output."""
import cProfile, collections, gc, hashlib, json, os, pickle, pstats, resource, sys, time, zlib
from pathlib import Path
sys.path.insert(0, os.getcwd()); sys.setrecursionlimit(20000)
from benchmarks.defects4j.packs import Packs
from src.javagraph import graph as G
from src.javagraph.dependence import EXCEPTION, RESULT, Dependences
from src.javagraph.project import Project
from src.javagraph.pruning import Pruning
from src.javagraph.ranking import Candidates
from src.javagraph.walk import Start, Walk
import src.javagraph.library as L
pack, bug, folder, out, *profile = sys.argv[1:]
packs = Packs([pack]); files = packs.record(bug)["files"]
for path, sha in files: packs.parsed(sha)
parsed = [(path, *packs.parsed(sha)) for path, sha in files]
starts, known = json.load(open(Path(folder) / "starts.json"))
starts = [Start(m, line, cost, whole, log) for m, line, whole, cost, log in starts]; known = {k: (a, n, c) for k, a, n, c in known}
peak = lambda: resource.getrusage(resource.RUSAGE_SELF).ru_maxrss >> 10
gc.disable()
def step(name, f, inside=False):
    if profile and not inside:
        pr = cProfile.Profile(); pr.enable(); t = time.perf_counter(); r = f(); pr.disable()
        print(f"##### {name} with the profiler {time.perf_counter() - t:.1f} s"); s = pstats.Stats(pr); s.strip_dirs().sort_stats("tottime").print_stats(28); s.print_callers(6)
        return r
    t, c = time.perf_counter(), time.process_time(); r = f()
    if not (inside and profile): print(f"{bug} {name:14s} wall {time.perf_counter() - t:7.2f} cpu {time.process_time() - c:7.2f} peak {peak()} MB", flush=True)
    return r
for n in ("Targets", "Names", "Types", "Calls", "Flows", "Library", "Functions", "Changes"):
    c = getattr(G, n); setattr(G, n, (lambda c, n: lambda *a: step("  " + n, lambda: c(*a), True))(c, n))
old = L.Library.read_calls; L.Library.read_calls = lambda self: step("  read_calls", lambda: old(self), True)
def build():
    p = Project(parsed); return p, G.Graph(p)
p, g = step("graph", build); n = len(p.methods)
d = Dependences(g, known)
w = step("walk", lambda: Walk(d, starts)); silent = step("forgotten", lambda: w.forgotten)
label = lambda m: f"{p.label(m)}/{len(p.methods[m].params)}"
absent = {m for m in range(n) if zlib.crc32(label(m).encode()) % 10 == 0} - {s.method for s in starts}
never = [m for m in range(n) if not g.callers.get(m) and not g.groups.of_method.get(m)]
pruning = Pruning(g); kept = step("kept", lambda: pruning.may_have_run(never, absent)); near = step("calls to logs", lambda: Candidates(g, range(n)).calls_to_logs(pruning, kept, {m for m in kept if zlib.crc32(label(m).encode()) % 10 == 1})); inside = step("walk inside", lambda: Walk(Dependences(g, known), starts, only=kept))
def ends(w): return sorted((x[0], x[1], c) for x, c in w.reached() if x[0] in (RESULT, EXCEPTION))
short = lambda x: hashlib.sha1(repr(x).encode()).hexdigest()[:16]
pairs = lambda x: sorted(x.items())
result = {"calls": short([[sorted(t) for t in ts] for ts in g.targets.of_method]), "cost": pairs(w.cost), "forgotten": pairs(silent), "kept": sorted(kept), "calls to logs": hashlib.sha1(near.tobytes()).hexdigest(), "ends": short(ends(w)),
          "inside": pairs(inside.cost), "inside forgotten": pairs(inside.forgotten), "inside ends": short(ends(inside)), "raises": sorted(g._raising[0]), "fails": sorted(g._failing),
          "writes": short(sorted((x, len(y)) for x, y in g.changes.writes.items())), "content": short(sorted((x, y) for x, y in g.changes.content_changes.items() if y)), "calls_on": short(sorted((x, y) for x, y in g.changes.calls_on.items() if y)),
          "groups": short(sorted(tuple(sorted(x)) for x in g.groups.methods)), "enters": short(sorted(g.library.enters.items()))}
pickle.dump(result, open(out, "wb"))
print(bug, "methods", n, "files", len(files), "nodes", len(d.nodes), "reached", len(w.cost), "kept", len(kept), "peak", peak(), "MB")
print("OUTPUT", bug, {k: (v if isinstance(v, str) else (len(v), short(v))) for k, v in result.items()})
bits = lambda xs: (len(xs), sum(xs), max(xs, default=0))
print("SIZES changes: every", len(g.changes.every), "uses", len(g.changes.uses), "own", bits([len(u.own) for u in g.changes.uses]), "parts", bits([len(u.parts) for u in g.changes.uses]), "passed", bits([len(u.passed) for u in g.changes.uses]))
print("SIZES groups", bits([len(x) for x in g.groups.methods]), "bundles", bits([len(x) for x in g.groups.of_bundle]), "target groups", len(g.target_group), "of", len(set(g.target_group.values())), "held lists", bits([len(x) for x in {id(x): x for x in g.library.held.values()}.values()]))
print("SIZES targets", collections.Counter(min(len(t), 10 ** len(str(len(t)))) for ts in g.targets.of_method for t in ts).most_common(8))
