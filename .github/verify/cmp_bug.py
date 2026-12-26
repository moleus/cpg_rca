"""Temporary: python cmp_bug.py OLD_RESEARCH_DIR PACKS_GLOB BUG ... : calls, groups, changes and costs of the original and the new code"""
import collections, glob, math, os, sys, types
os.environ["BENCH_VIEW"] = "line"
sys.path[:0] = [os.getcwd(), sys.argv[1] + "/flow", sys.argv[1] + "/scale"]
sys.setrecursionlimit(20000)
import time
import bench
from benchmarks.defects4j import experiment as e
from benchmarks.defects4j.packs import Packs, Bug
from src.javagraph.dependence import Dependences
from src.javagraph.pruning import Pruning
from src.javagraph.walk import Walk
ZIPS = sorted(glob.glob(sys.argv[2]))
store = bench.Store(ZIPS, 10 ** 9); store.fresh(); packs = Packs(ZIPS)
failed = 0
for name in sys.argv[3:]:
    t = time.process_time(); x = bench.opened(store, name); o, s = x.graph, x.snap; t1 = time.process_time()
    b = Bug(packs, name); g, p = b.graph, b.project; t2 = time.process_time()
    lab = lambda m: f"{p.label(m)}:{p.methods[m].start}"
    print(name, "methods", s.n, len(p.methods), "seconds old %.1f new %.1f" % (t1 - t, t2 - t1))
    n = 0
    for m in range(s.n):
        a = [list(t) for t in s.targets_of.get(m, [])]; c = [list(t) for t in g.targets.of_method[m]]
        for i, (q, w) in enumerate(zip(a, c)):
            if sorted(q) != sorted(w):
                n += 1
                if n < 8: print("  TARGETS", lab(m), i, p.values[m].calls.get(i) and p.values[m].calls[i][:2], p.values[m].calls[i].line, "old", [lab(t) for t in q][:4], len(q), "new", [lab(t) for t in w][:4], len(w))
    failed += n
    print("  calls that differ", n, "open", len(o.open ^ g.targets.open), "by name", len(set(o.unknown_calls) ^ g.targets.by_name))
    gs = lambda gr, ids: sorted({tuple(sorted(gr[i])) for i in ids})
    n = 0
    bundle = lambda b: g.groups.of_bundle[b]
    for k in set(o.lib) | set(g.library.run_by_call):
        a = gs(o.groups, o.lib.get(k, ())); c = gs(g.groups.methods, g.groups.of_bundle[g.bundle(*k)])
        if a != c:
            n += 1
            if n < 6:
                call = p.values[k[0]].calls[k[1]]
                print("  LIB", lab(k[0]), k[1], call.name, call.receiver, call.arg_shapes, call.line, "only old", [[lab(t) for t in y][:3] for y in a if y not in c][:3], "only new", [[lab(t) for t in y][:3] for y in c if y not in a][:3])
    failed += n
    print("  library calls that differ", n)
    n = 0
    for m in range(s.n):
        a = gs(o.groups, o.hidden.get(m, ())); c = gs(g.groups.methods, bundle(g.library.run_by_language[m]))
        if a != c or set(o.hidden_at[m][0]) != set(g.library.language_calls[m][0]) or o.hidden_at[m][1] != g.library.language_calls[m][1]:
            n += 1
            if n < 4: print("  LANG", lab(m), [[lab(t) for t in y] for y in a if y not in c][:2], [[lab(t) for t in y] for y in c if y not in a][:2], o.hidden_at[m], g.library.language_calls[m])
    failed += n
    print("  language", n, "implicit", {k: v for k, v in o.implicit.items() if v} == {k: v for k, v in g.calls.implicit.items() if v}, "enters", o.enters == g.library.enters, "inner", {k: sorted(v) for k, v in o.inner.items()} == {k: sorted(v) for k, v in g.library.callbacks.items()})
    new, old = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
    of_place, passed = collections.defaultdict(list), collections.defaultdict(list)
    for pl, ns in g.changes.writes.items(): of_place[pl] += [g.changes.every[n] for n in ns]
    def flat(u, got):
        got |= u.own
        for q in u.parts: flat(q, got)
        return got
    for u in g.changes.uses:
        for pl in flat(u, set()): of_place[pl] += [g.changes.every[n] for n in u.changes]; passed[pl] += u.passed
    for m, v in enumerate(p.values):
        for z in v.stores:
            pl = [q for q in [(m, z.holder[1], "variable")] if q in of_place] if z.holder[0] == "local" and z.holder[1] not in v.params else ()
            for q in pl: of_place[q].remove(next(c for c in of_place[q] if c.method == m and c.line == z.line and c.sources == z.sources and c.conditions == z.conditions and c.effect == "changed"))
    for pl, cs in of_place.items():
        for c in cs: new[tuple(pl)[:2] + (pl.kind,)][c.method, c.effect != "written", len(set(c.sources)), c.conditions, c.line, c.effect == "may change"] += 1
    for kind, table in (("field", o.writers), ("variable", o.changed)):
        for pl, cs in table.items():
            for c in cs:
                choice = o.facts(c[0]).choices
                old[pl + (kind,)][c[0], bool(c[3]), len({(z[0], choice[int(z[1][1:])]) if z[0] == "s" and z[1][:1] == "|" else z for z in c[1]}), c[2], c[4], len(c) > 5] += 1
    d = [k for k in set(old) | set(new) if old[k] != new[k]]; failed += len(d)
    print("  changes that differ", len(d), [(k, [(lab(z[0]), z[1:]) for z in old[k] - new[k]], [(lab(z[0]), z[1:]) for z in new[k] - old[k]]) for k in d[:4]])
    pa = {k: sorted(v) for k, v in o.passed.items() if v}; pb = {(("F", tuple(k)[:2]) if k.kind == "field" else ("L",) + tuple(k)[:2]): sorted(v) for k, v in passed.items() if v}
    print("  passed differ", sum(pa.get(k) != pb.get(k) for k in set(pa) | set(pb)))
    o.raises(0); o.can_fail(0); o.filling = o.find_filling()
    print("  raises", len(o.raising ^ g._raising[0]), "fail", len(o.failing ^ g._failing), "fills", len((o.filling or set()) ^ g.changes._filled),
          "raising groups", gs(o.groups, o.raising_groups) == gs(g.groups.methods, g._raising[1]),
          "loaders", sum(collections.Counter(o.loaders.get(m, ())) != g.loaders.get(g.loaded_with.get(m), collections.Counter()) for m in range(s.n)))
    dep = Dependences(g, ignored_callers=b.other_tests)
    def compare(what, oldc, newc, why=True):
        global failed
        clip = lambda c: {m: v for m, v in c.items() if v <= 40}
        a, c = clip(oldc), clip(newc)
        diff = sorted((min(a.get(m, 99), c.get(m, 99)), m) for m in set(a) | set(c) if abs(a.get(m, 99) - c.get(m, 99)) > 1e-6)
        print("  ", what, len(a), len(c), "differ", len(diff), "beyond the limit", len(oldc) - len(a)); failed += len(diff)
        for v, m in diff[:3] if why else ():
            print("     ", lab(m), p.path(m), "old", oldc.get(m), "new", newc.get(m))
            q = [q for q in o.best if q[0] not in "FHGKP" and q[1] == m]
            if q: print("       OLD", [(r, round(o.best[r], 2)) for r in o.why(min(q, key=lambda r: o.best[r]))][-8:])
            print("       NEW", [(r, round(w._best[dep.number_of[r]], 2)) for r in w.path({m})][-8:])
    def ends(what, w):
        global failed
        a = {({"R": "result", "X": "exception"}[k[0]], k[1]): v for k, v in o.best.items() if k[0] in "RX" and v <= 40}; c = {n: v for n, v in w.reached() if n[0] in ("result", "exception")}
        d = [k for k in a.keys() | c.keys() if abs(a.get(k, 99) - c.get(k, 99)) > 1e-6]; failed += len(d)
        print("  ends", what, len(a), len(c), "differ", len(d), [(k[0], lab(k[1]), a.get(k), c.get(k)) for k in d[:3]])
    t = time.process_time(); c = dict(o.slice(x.starts, x.known, barred=x.barred)); t1 = time.process_time(); w = Walk(dep, b.starts); t2 = time.process_time()
    print("  walk seconds old %.2f new %.2f" % (t1 - t, t2 - t1), "nodes", len(o.best), sum(1 for _ in w.reached()), "exhausted", o.exhausted)
    compare("cost", c, w.cost); compare("forgotten", o.silent(), w.forgotten, False); ends("everywhere", w)
    pr = Pruning(g); initializers = {m for ms in g.calls.implicit.values() for m in ms}
    print("  roots", set(x.roots) ^ set(b.roots), "not run", x.others ^ b.not_run, "good", len(x.good ^ b.candidates), "starts", [tuple(q)[:2] for q in x.starts], b.starts)
    for share in (10, 30):
        ka, kb = bench.pruned(x, share), e.kept_methods(b, pr, share); failed += len(ka ^ kb)
        print("  kept", share, len(ka), len(kb), [lab(m) for m in ka - kb][:5], [lab(m) for m in kb - ka][:5])
        c = dict(o.slice(x.starts, x.known, barred=x.barred, only=ka | x.seen | x.tests | x.parts)); w = Walk(dep, b.starts, only=kb | {b.failing} | b.tests | initializers)
        compare(f"cost inside {share}", c, w.cost); compare(f"forgotten inside {share}", o.silent(), w.forgotten, False); ends(f"inside {share}", w)
print("FAILED" if failed else "same", failed)
