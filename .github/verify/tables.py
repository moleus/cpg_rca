"""Temporary: feature tables of the original code. python tables.py OLD_RESEARCH_DIR OUT PACKS.zip ..."""
import json, math, os, sys, types
from pathlib import Path
import numpy as np
research, out, *zips = sys.argv[1:]
os.environ["BENCH_VIEW"] = "line"
sys.path[:0] = [research + "/flow", research + "/scale"]
sys.setrecursionlimit(20000)
import bench, flowgraph, last
if os.environ.get('PATCHED'):
    flowgraph.math = types.SimpleNamespace(log2=lambda n: round(math.log2(n) * 2 ** 38) / 2 ** 38)      # exact sums, as in the new code
import flowfacts
def safe(data, n, f=None):                  # the original drops the type arguments of a file without methods
    try:
        return flowfacts.parse(data, f)
    except (RecursionError, AttributeError, IndexError, TypeError):
        return [flowfacts.EMPTY_FACTS] * n, {}, {}, {}, {}, set(), set(), {}, {}
if os.environ.get('PATCHED'):
    flowfacts.safe = safe
messages = json.loads(Path("benchmarks/defects4j/messages.json").read_text())
store = bench.Store(zips, 10 ** 9)
store.fresh()
Path(out).mkdir(exist_ok=True)
def work(name):
    record = dict(messages=messages[name], methods=[], tests_run=1, failing_covered={}, counts={})
    np.savez_compressed(f"{out}/{name}.npz", **last.table(bench.opened(store, name), record))
    return [name]
print(len(bench.split([n for n in sorted(store.bugs) if not os.environ.get('ONLY') or n in os.environ['ONLY'].split()], os.cpu_count(), work)), "bugs")
