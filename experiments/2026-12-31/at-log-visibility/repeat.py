"""Repeat the two real post-import builder stages on AK's lossless graph."""
import json
import os
from pathlib import Path
import resource
import sys
import time
import networkx as nx

work, mode = Path(sys.argv[1]).resolve(), sys.argv[2]
os.chdir(work)
sys.path.insert(0, str(work / {"base": "base", "flow": "at/patch", "on": "at/both"}[mode]))
import builder
os.environ["CPG_RCA_RETURN_LOGS"] = str(int(mode in ("flow", "on")))
os.environ["CPG_RCA_PRINT_CONCAT"] = str(int(mode=="on"))
g = nx.node_link_graph(json.loads(Path("graph.json").read_text()), edges="edges")
out = Path("at") / ("repeat-" + mode)
out.mkdir()
cpu, wall = time.process_time(), time.perf_counter()
templates, _ = builder.build_log_trie(g, out)
index = builder.build_entrypoint_artifacts(g, templates, out)
times = dict(elapsed_seconds=round(time.perf_counter()-wall,3),
             cpu_seconds=round(time.process_time()-cpu,3),
             max_rss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
assert len(index)==43 and all(row["status"]=="ok" for row in index)
out.with_suffix(".cost").write_text(json.dumps(times))
print(mode, times)
