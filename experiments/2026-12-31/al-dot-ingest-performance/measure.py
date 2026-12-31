"""One fresh Linux process, same read/parse/convert boundary as AD."""
from collections import Counter
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import resource
import sys
import time

variant, filename, trial, output = sys.argv[1:]
assert os.environ["PYTHONHASHSEED"] == "0" and not sys.flags.optimize
assert sys.version_info[:3] == (3, 12, 14)
versions = {"networkx": "3.6.1", "pyparsing": "3.3.2", "pydot": "4.0.1"}
assert all(importlib.metadata.version(k) == v for k, v in versions.items())
sys.path.insert(0, str(Path(variant).resolve()))
import builder

dot = Path(filename)
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
original = sha(dot)
assert Path(builder.__file__).resolve() == Path(variant, "builder.py").resolve()
cpu = time.process_time_ns()
start = time.perf_counter_ns()
g = builder.load_cpg(dot)
wall = time.perf_counter_ns() - start
cpu = time.process_time_ns() - cpu
peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
assert sha(dot) == original

# Preserve order (including adjacency, attributes, and parallel keys), types and quotes.
h = hashlib.sha256()
def record(value):
    h.update((repr(value)+"\n").encode("utf-8"))

record((type(g).__name__, g.graph))
for item in g.nodes(data=True):
    record(item)
for item in g.edges(keys=True, data=True):
    record(item)
for item in g.in_edges(keys=True, data=True):
    record(item)
calls = Counter((s, t) for s, t, attrs in g.edges(data=True) if attrs.get("label") == '"CALL"')
if filename == "dot/export.dot":
    raw = Counter(re.findall(r'^\s*"(\d+)" -> "(\d+)" \[label="CALL" ', dot.read_text(), re.M))
    assert raw == calls and raw.total() == 2423
    assert (len(g), g.number_of_edges()) == (11666, 78254)
    assert all(g.nodes[s]["label"] == '"CALL"' and g.nodes[t]["label"] == '"METHOD"' for s,t in calls)

result = dict(fixture=filename, variant=variant, trial=int(trial), affinity=sorted(os.sched_getaffinity(0)),
              builder_sha256=sha(builder.__file__), bytes=dot.stat().st_size, dot_sha256=original,
              graph_sha256=h.hexdigest(), nodes=len(g), edges=g.number_of_edges(), call_edges=calls.total(),
              wall_sec=wall/1e9, cpu_sec=cpu/1e9, peak_rss_KiB=peak)
Path(output).write_text(json.dumps(result, indent=2)+"\n")
print(result, flush=True)
