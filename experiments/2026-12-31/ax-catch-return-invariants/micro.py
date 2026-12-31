"""Measure only semantic graph construction for the same 17 MethodGraphs."""
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import statistics
import sys
import time

sys.path.insert(0, str(Path("patched").resolve()))
import builder

graph = builder.load_cpg(Path("services/cases/export.dot"))
engine = builder.EntrypointFlow(graph, max_depth=5)
methods = [engine._mc.build(r.node_id) for r in builder.EntrypointDetector(graph).detect()]
assert len(methods) == 17


def normalize():
    return [engine._build_semantic_graph(method) for method in methods]


def fingerprint(graphs):
    return hashlib.sha256(json.dumps([
        [[asdict(n) for n in g.nodes.values()], [asdict(e) for e in g.edge_list]]
        for g in graphs], default=builder._json_default, sort_keys=True).encode()).hexdigest()


settings = {"off": "0", "typed": "typed", "on": "1"}
reference, costs = {}, {mode: [] for mode in settings}
for mode, setting in settings.items():
    os.environ["CPG_RCA_EXCEPTION_EDGES"] = setting
    reference[mode] = fingerprint(normalize())
for i in range(21):
    order = list(settings)
    for mode in order[i%3:] + order[:i%3]:
        os.environ["CPG_RCA_EXCEPTION_EDGES"] = settings[mode]
        before = time.process_time_ns()
        graphs = normalize()
        elapsed = (time.process_time_ns() - before) / 1e6
        assert fingerprint(graphs) == reference[mode]
        costs[mode].append(round(elapsed, 4))
        del graphs
summary = {mode: dict(cpu_ms=times, median_ms=statistics.median(times), sha256=reference[mode])
           for mode, times in costs.items()}
Path("micro.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
