"""Temporary: seconds and memory of the frozen code on the sources that the command reads. python frozen_kafka.py OLD_RESEARCH_DIR REPO"""
import gc, os, resource, sys, time
from pathlib import Path
R = sys.argv[1]; sys.path[:0] = [os.getcwd(), R + "/flow", R + "/scale"]; sys.setrecursionlimit(20000); gc.disable()
from src.javagraph.project import is_production
import flowfacts, javafacts
from flowgraph import FlowGraph
from snapshot import Snapshot
def step(n, f):
    c = time.process_time(); r = f(); print(f"{n:14s} {time.process_time() - c:6.2f} s, peak {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss >> 10} MB", flush=True); return r
root = Path(sys.argv[2]); paths = [p for p in sorted(p.relative_to(root).as_posix() for p in root.rglob("*.java") if p.is_file()) if is_production(p)]
data = [(root / p).read_bytes() for p in paths]
facts = step("read 1", lambda: [javafacts.parse(d) for d in data])
flow = step("read 2", lambda: [flowfacts.parse(d) for d in data])
def build():
    s = Snapshot(list(zip(paths, facts))); s.build(False); return s, FlowGraph(s, flow)
s, g = step("graph", build)
m = [m for m in range(s.n) if s.path(m).endswith("internals/Sender.java") and s.m(m)[javafacts.M_NAME] == "run"][0]
cost = step("walk", lambda: g.slice([(m, 253, True, 0.0)], budget=10 ** 9))
print(s.n, "methods; nodes", len(g.best), "reached", len(cost), "exhausted", g.exhausted)
