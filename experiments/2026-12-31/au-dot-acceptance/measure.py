"""One fresh interpreter per sample. Run in prepare.sh's working directory."""
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def snapshot(g):
    # No sorting, including attributes and the MultiDiGraph key dictionaries.
    return {
        "graph": repr((type(g), g.graph)),
        "nodes": repr(list(g.nodes(data=True))),
        "edges": repr(list(g.edges(keys=True, data=True))),
        "incoming": repr(list(g.in_edges(keys=True, data=True))),
        "succ": repr(g._succ),
        "pred": repr(g._pred),
    }


def versions():
    import pydot
    import pyparsing
    import networkx
    return [pydot.__version__, pyparsing.__version__, networkx.__version__]


def timed_load(loader, path):
    t = time.perf_counter_ns()
    c = time.process_time_ns()
    try:
        g = loader(path)
        outcome = "ok"
    except ValueError as exc:
        outcome = repr(exc)
        g = None
    cpu = time.process_time_ns() - c
    wall = time.perf_counter_ns() - t
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return g, dict(wall_ns=wall, cpu_ns=cpu, rss_kib=rss, outcome=outcome)


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    mode, source, outfile = sys.argv[1:]
    sys.path.insert(0, str(Path(mode).resolve()))
    import builder
    assert os.environ["PYTHONHASHSEED"] == "0" and sys.version_info[:3] == (3, 12, 14)
    assert len(os.sched_getaffinity(0)) == 1
    assert "pydot.dot_parser" not in sys.modules and "pyparsing" not in sys.modules
    path = Path(source)
    before = digest(path)
    graph, row = timed_load(builder.load_cpg, path)
    assert versions() == ["4.0.1", "3.3.2", "3.6.1"]
    assert before == digest(path)
    row.update(mode=mode, sha256=before, size=path.stat().st_size)
    if graph is not None:
        row.update(nodes=len(graph), edges=graph.number_of_edges())
        full = snapshot(graph)
        row["digests"] = {k: hashlib.sha256(v.encode()).hexdigest() for k, v in full.items()}
        if source == "dot/export.dot":
            # Byte comparison across runs is local. Never publish graph contents.
            for k, v in full.items():
                ref = Path("reference") / k
                if ref.exists():
                    assert ref.read_bytes() == v.encode(), k
                else:
                    ref.write_bytes(v.encode())
    print(mode, source, round(row["wall_ns"] / 1e9, 4), row.get("nodes"), row.get("edges"),
          flush=True)
    Path(outfile).write_text(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
