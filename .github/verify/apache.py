"""Temporary: one packed Apache bug. python apache.py starts|old|new|compare CODE PACK BUG DIR"""
import gc, json, math, os, pickle, resource, sys, time
from pathlib import Path
what, code, pack, bug, folder = sys.argv[1:]
folder = Path(folder); folder.mkdir(exist_ok=True); sys.setrecursionlimit(20000)
peak = lambda: resource.getrusage(resource.RUSAGE_SELF).ru_maxrss >> 10
def step(n, f):
    t, c = time.perf_counter(), time.process_time(); r = f(); print(f"{what} {bug} {n:8s} wall {time.perf_counter() - t:8.1f} s cpu {time.process_time() - c:8.1f} s peak {peak()} MB", flush=True); return r
def dump(name, calls, cost, silent):
    pickle.dump((calls, cost, silent), open(folder / name, "wb"))
if what in ("starts", "old"):
    sys.path[:0] = [code + "/flow", code + "/scale"]
    import bench
    from flowgraph import FlowGraph, starts_of
    from snapshot import Snapshot
    store = bench.Store([pack], 10 ** 9); store.fresh(); b = store.bug(bug)
    facts = step("read", lambda: [store.facts(s) for _, s in b["files"]])
    snap = Snapshot([(p, f[0]) for (p, _), f in zip(b["files"], facts)]); snap.build(False)
    if what == "starts":
        import features
        case = features.Case(snap, [s for _, s in b["files"]], features.FileCache(), b["observed"], "", None)
        starts, known = starts_of(case.frames(), case.emitters())
        json.dump([[[*map(int, s[:2]), bool(s[2]), float(s[3]), bool(getattr(s, "log", False))] for s in starts], [[int(k), int(v[0]), int(v[1]), v[2]] for k, v in known.items()]], open(folder / "starts.json", "w"))
        print("starts", len(starts), "stack callers", len(known), "methods", snap.n, "files", len(b["files"]))
    else:
        from flowgraph import LogLine
        starts, known = json.load(open(folder / "starts.json"))
        graph = step("graph", lambda: FlowGraph(snap, [f[1] for f in facts]))
        starts = [(LogLine if log else tuple)((m, line, whole, cost)) for m, line, whole, cost, log in starts]
        cost = step("walk", lambda: graph.slice(starts, {k: (a, n, c) for k, a, n, c in known}, budget=10 ** 9))
        silent = step("silent", graph.silent)
        print("nodes", len(graph.best), "methods reached", len(cost), "of", snap.n)
        if (folder / "new").exists():
            ours = pickle.load(open(folder / "new", "rb"))[1]
            bad = [m for m in cost if cost[m] <= 40 and abs(cost[m] - ours.get(m, 99)) > 1e-9][:4]
            json.dump(bad, open(folder / "differ.json", "w")); lab = lambda m: snap.path(m).rsplit("/", 1)[-1] + ":" + str(snap.m(m)[4]) + ":" + str(snap.m(m)[1])
            for m in bad:
                ns = [n for n in graph.best if n[0] not in "FHGKP" and n[1] == m]
                print("OLD", m, lab(m), snap.m(m)[:5], cost[m], "ours", ours.get(m)); [print("      ", n, round(graph.best[n], 3), lab(n[1]) if n[0] not in "FHGKP" else "") for n in (graph.why(min(ns, key=lambda n: graph.best[n])) if ns else ())]
        dump(f"old-{Path(code).parts[-2]}", [hash(tuple(tuple(sorted(t)) for t in snap.targets_of.get(m, []))) for m in range(snap.n)], cost, silent)
elif what == "new":
    sys.path.insert(0, os.getcwd())
    from benchmarks.defects4j.packs import Packs
    from src.javagraph.dependence import Dependences
    from src.javagraph.graph import Graph
    from src.javagraph.project import Project
    from src.javagraph.walk import Start, Walk
    packs = Packs([pack]); files = packs.record(bug)["files"]
    parsed = step("read", lambda: [(path, *packs.parsed(sha)) for path, sha in files])
    gc.disable()
    def build():
        p = Project(parsed); return p, Graph(p)
    p, graph = step("graph", build)
    starts, known = json.load(open(folder / "starts.json"))
    starts = [Start(m, line, cost, whole, log) for m, line, whole, cost, log in starts]
    w = step("walk", lambda: Walk(Dependences(graph, {k: (a, n, c) for k, a, n, c in known}), starts)); silent = step("silent", lambda: w.forgotten)
    print("nodes", len(w.dependences.nodes), "methods reached", len(w.cost), "of", len(p.methods), "in", len(files), "files")
    if (folder / "differ.json").exists():
        for m in json.load(open(folder / "differ.json")):
            print("NEW", m, p.label(m), p.path(m), p.methods[m].start, w.cost.get(m)); [print("      ", n, round(w._best[w.dependences.number_of[n]], 3), p.label(n[1]) if isinstance(n[1], int) and n[0] in ("call", "result", "run", "site", "change", "passed", "before", "failed", "exception", "failure", "argument", "caught", "filled", "condition") else "") for n in w.path({m})]
    dump("new", [hash(tuple(tuple(sorted(t)) for t in ts)) for ts in graph.targets.of_method], w.cost, silent)
else:
    new = pickle.load(open(folder / "new", "rb"))
    for f in sorted(folder.glob("old-*")):
        old = pickle.load(open(f, "rb")); n = len(old[0])
        print(bug, f.name, "methods", n, len(new[0]), "methods whose calls differ", sum(a != b for a, b in zip(old[0], new[0])))
        for title, a, b in (("cost", old[1], new[1]), ("silent", old[2], new[2])):
            a = {m: c for m, c in a.items() if c <= 40}; d = [m for m in a.keys() | b.keys() if not math.isclose(a.get(m, 99), b.get(m, 99), abs_tol=1e-9)]
            print("  ", title, len(a), len(b), "differ", len(d), "largest", max([abs(a.get(m, 99) - b.get(m, 99)) for m in d], default=0), "only in one", len(a.keys() ^ b.keys()))
