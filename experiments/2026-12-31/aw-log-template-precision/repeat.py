"""Re-run the release builder stages on the lossless import from AT prepare.sh."""
import json
import os
from pathlib import Path
import resource
import sys
import time
import networkx as nx

os.chdir(Path(sys.argv[1]).resolve())
mode = sys.argv[2]
assert mode in {"on", "typed"}
code = Path("patched" if mode == "typed" else "at/both")
os.environ.update(CPG_RCA_PRINT_CONCAT="1", CPG_RCA_RETURN_LOGS="1",
                  CPG_RCA_TYPED_LOGS=str(int(mode == "typed")))
sys.path.insert(0, str(code.resolve()))
import builder

out = Path("repeat")/mode/"cli"
out.mkdir(parents=True)
graph = nx.node_link_graph(json.loads(Path("graph.json").read_text()), edges="edges")
t = time.perf_counter()
templates, _ = builder.build_log_trie(graph, out)
index = builder.build_entrypoint_artifacts(graph, templates, out)
timing = dict(wall_ms=round((time.perf_counter()-t)*1000, 3),
              rss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
assert len(index) == 43 and all(row["status"] == "ok" for row in index)
(out.parent/"repeat.cost").write_text(json.dumps(timing)+"\n")
print(mode, timing)
