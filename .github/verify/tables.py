"""Temporary: feature tables of the original code. python tables.py OLD_RESEARCH_DIR OUT PACKS.zip ..."""
import json, math, os, sys, types
from pathlib import Path
import numpy as np
research, out, *zips = sys.argv[1:]
os.environ["BENCH_VIEW"] = "line"
sys.path[:0] = [research + "/flow", research + "/scale"]
sys.setrecursionlimit(20000)
import bench, last
messages = json.loads(Path("benchmarks/defects4j/messages.json").read_text())
store = bench.Store(zips, 10 ** 9)
store.fresh()
Path(out).mkdir(exist_ok=True)
def work(name):
    record = dict(messages=messages[name], methods=[], tests_run=1, failing_covered={}, counts={})
    np.savez_compressed(f"{out}/{name}.npz", **last.table(bench.opened(store, name), record))
    return [name]
print(len(bench.split([n for n in sorted(store.bugs) if not os.environ.get('ONLY') or n in os.environ['ONLY'].split()], os.cpu_count(), work)), "bugs")
