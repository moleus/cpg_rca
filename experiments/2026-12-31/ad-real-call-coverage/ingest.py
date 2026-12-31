"""Load whole Joern DOT through f8bb418's unchanged importer and verify native edges."""
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from builder import load_cpg


def main():
    dot = Path("dot/export.dot")
    start = time.perf_counter()
    graph = load_cpg(dot)
    elapsed = time.perf_counter() - start
    native = Counter((s, t) for s, t, attrs in graph.edges(data=True) if attrs["label"] == '"CALL"')
    raw = Counter(re.findall(r'^\s*"(\d+)" -> "(\d+)" \[label="CALL" ', dot.read_text(), re.M))
    assert raw and raw == native
    assert all(graph.nodes[s]["label"] == '"CALL"' and graph.nodes[t]["label"] == '"METHOD"'
               for s, t in native)
    stats = {
        "loader_seconds": round(elapsed, 3), "dot_bytes": dot.stat().st_size,
        "nodes": len(graph), "edges": graph.number_of_edges(),
        "native_edges": raw.total(), "native_unique": len(raw),
    }
    print(stats, flush=True)
    Path("loader.json").write_text(json.dumps(stats, indent=2) + "\n")
    # Local intermediate only. Contains the full program.
    with open("graph.json", "w") as out:
        json.dump(nx.node_link_data(graph, edges="edges"), out)


if __name__ == "__main__":
    main()
