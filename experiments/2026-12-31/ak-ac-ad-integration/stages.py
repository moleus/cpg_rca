"""Fresh workers for post-import costs independent of pydot parsing."""
import json
import os
from pathlib import Path
import resource
import subprocess as sp
import sys
import time

work = Path(sys.argv[1]).resolve()
os.chdir(work)
if len(sys.argv) == 2:
    os.environ["PYTHONHASHSEED"] = "0"
    order = ["base", "ac", "hybrid"]
    for k in range(3):
        for v in order[k:] + order[:k]:
            sp.run([sys.executable, "-B", __file__, work, v, str(k+1)], check=True)
    sys.exit()

import networkx as nx
variant, n = sys.argv[2:]
sys.path.insert(0, str(work / variant))
import builder

graph = nx.node_link_graph(json.loads(Path("graph.json").read_text()), edges="edges")
out = Path(f"{variant}-stage-{n}")
out.mkdir()
cpu, wall = time.process_time(), time.perf_counter()
templates, _ = builder.build_log_trie(graph, out)
index = builder.build_entrypoint_artifacts(graph, templates, out)
seconds = time.perf_counter() - wall
cost = dict(elapsed_seconds=round(seconds, 3), cpu_seconds=round(time.process_time()-cpu, 3),
            max_rss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
assert index and all(row["status"] == "ok" for row in index)
Path(str(out)+".json").write_text(json.dumps(cost))
print(out, cost, flush=True)
