"""Time, memory and exact output of every step of one bug, as in the tables of the recount. usage: profile_walk.py OUT.json PROFILE(0/1) PACKS.zip -- BUG ..."""
import collections, cProfile, gc, hashlib, json, os, pstats, resource, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "scale"), str(HERE / "papers")]
sys.setrecursionlimit(20000)
import bench
import flowgraph
from slicing import Slice
from snapshot import Snapshot

NODES = 60000                                          # WALK_NODES of project.py
cut = sys.argv.index("--")
out, profiled, packs, names = Path(sys.argv[1]), sys.argv[2] == "1", sys.argv[3:cut], sys.argv[cut + 1:]


def peak():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // (1024 if sys.platform == "linux" else 1024 ** 2)


def now():
    if sys.platform != "linux":
        return 0
    return int(next(x for x in open("/proc/self/status") if x.startswith("VmRSS")).split()[1]) // 1024


def digest(x):
    return hashlib.sha1(repr(x).encode()).hexdigest()


def step(name, record, work):
    profile, t = cProfile.Profile() if profiled else None, time.time()
    got = profile.runcall(work) if profile else work()
    record["time"][name] = spent = round(time.time() - t, 1), now(), peak()
    print(f"  {name}: {spent[0]} s, now {spent[1]} MB, peak {spent[2]} MB", flush=True)
    if profile:
        pstats.Stats(profile).sort_stats("tottime").print_stats(16)
    return got


def counted(cls):
    """Pushes by the kind of the node that is being opened, and how many of them were new or nearer."""
    class Counted(cls):
        seen = None

        def push(self, node, cost):
            here = (self.at[0] if getattr(self, "at", None) else "-") + ">" + node[0]
            self.seen[here][0] += 1
            self.seen[here][1] += cost < self.best.get(node, 1e9)
            return super().push(node, cost)
    return Counted


def study(store, name):
    record = {"time": {}}
    b = store.bug(name)
    facts = step("parse", record, lambda: [store.facts(s) for _, s in b["files"]])

    def build():
        snap = Snapshot([(p, f[0]) for (p, _), f in zip(b["files"], facts)])
        snap.build(False)
        return snap
    snap = step("snapshot", record, build)
    graph = step("graph", record, lambda: flowgraph.FlowGraph(snap, [f[1] for f in facts]))
    if profiled:
        tables = {n: v for n, v in vars(graph).items() if isinstance(v, (dict, list)) and len(v) > 1000 and n != "parsed"}
        sized = lambda v: sum(len(x) for x in (v.values() if isinstance(v, dict) else v) if hasattr(x, "__len__"))
        print("  tables (keys, entries):", sorted(((n, len(v), sized(v)) for n, v in tables.items()), key=lambda x: -x[1] - x[2])[:24], flush=True)
        lists = [ts for v in snap.targets_of.values() for ts in v if ts]
        print("  targets:", len(lists), "calls,", sum(map(len, lists)), "entries,", len({id(ts) for ts in lists}), "lists,", len({tuple(ts) for ts in lists}), "different", flush=True)
    import features
    case = features.Case(snap, [s for _, s in b["files"]], features.FileCache(), b["observed"], "", None)
    starts, known = flowgraph.starts_of(case.frames(), case.emitters())
    print("  methods", snap.n, "types", len(snap.types), "starts", len(starts), flush=True)
    if profiled:
        graph.__class__ = counted(flowgraph.FlowGraph)
        graph.seen = collections.defaultdict(lambda: [0, 0])
    cost = step("walk", record, lambda: graph.slice(starts, known, limit=14.0, budget=NODES))
    if profiled:
        print("  nodes", len(graph.best), "heap", len(graph.heap), "pushes:", sorted(((k, *v) for k, v in graph.seen.items()), key=lambda x: -x[1])[:16], flush=True)
        graph.__class__ = flowgraph.FlowGraph
    silent = step("silent", record, graph.silent)
    record["best"] = digest(sorted(graph.best.items(), key=repr))
    graph.best = graph.link = graph.heap = None
    search = Slice(graph)
    steps = step("queue", record, lambda: search.run(starts, known, NODES))
    print("  nodes", len(search.best), "heap", len(search.heap), "done", collections.Counter(k[0] for k in search.done), flush=True)
    record |= {"cost": digest(sorted(cost.items())), "silent": digest(sorted(silent.items())), "steps": digest(sorted(steps.items())),
               "places": digest(sorted(search.queue().items())), "sizes": [len(cost), len(silent), len(steps), len(search.best)]}
    return record


gc.disable()                                           # as in project.py: collected once per bug
store = bench.Store(packs, 10 ** 9)
store.fresh()
records = {}
for name in names:
    print(name, flush=True)
    records[name] = study(store, name)
    print(" ", records[name], flush=True)
    gc.collect()
    out.write_text(json.dumps(records, indent=1))
