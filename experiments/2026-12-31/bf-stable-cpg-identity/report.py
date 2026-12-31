"""Recompute all metrics from the local exports without contacting any service."""
import json
from pathlib import Path
import statistics
import sys
import time
from identity import Graph, edge_overlap, induced, match
from inputs import DATASETS, RUNS, digest, layout, sources, tree_hash, variant
from validation import audit


def diff_bytes(a, b):
    # Compare offsets, not edit distance. Skip equal blocks in the common case.
    shared = min(len(a), len(b))
    result = abs(len(a) - len(b))
    for k in range(0, shared, 65536):
        x, y = a[k:k+65536], b[k:k+65536]
        if x != y:
            result += sum(u != v for u, v in zip(x, y))
    return result


def read_graph(work, dataset, run, row, original):
    folder = work / dataset / run
    data, lines = variant(original, run)
    paths = layout(data, run)
    assert row["source_sha256"] == tree_hash(data)
    assert row["creation_sha256"] == digest(json.dumps(list(paths)).encode())
    assert all((folder / "snapshot" / name).read_bytes() == data[f] for name, f in paths.items())
    blob = (folder / "export/export.json").read_bytes()
    assert digest(blob) == row["graphson_sha256"]
    start = time.perf_counter()
    g = Graph(blob, data, paths)
    row["decode_ms"] = round(1000 * (time.perf_counter() - start), 3)
    assert len(g.p) == row["nodes"] and g.edges.total() == row["edges"]
    meta, = (g.p[i] for i in g.p if g.labels[i] == "META_DATA")
    assert meta["LANGUAGE"] == "JAVASRC" and meta["VERSION"] == "4.0.722"
    assert meta["OVERLAYS"] == ("base", "controlflow", "typerel", "callgraph", "dataflowOss")
    assert set(g.file.values()) == set(data) and g.calls <= g.file.keys()
    row.update(calls=len(g.calls), source_nodes=len(g.file), source_edges=induced(g, g.file),
               parallel_excess=g.edges.total()-len(g.edges), bad_parents=len(g.bad_parent))
    return g, lines, blob


def compare(a, b, x, y, blob_a, blob_b):
    samples = []
    for _ in range(5):
        start = time.perf_counter()
        strict, positional, stat = match(a, b)
        elapsed = (time.perf_counter() - start) * 1000
        kept = edge_overlap(a, b, strict)
        samples.append([round(elapsed, 3), round((time.perf_counter()-start)*1000, 3)])
    checks = audit(a, b, x, y, strict, positional)
    row = dict(strict_key=stat, mapped=len(strict), edges=kept,
               calls=len(a.calls & strict.keys()),
               same_node_id=sum(i == j for i, j in strict.items()),
               same_call_id=sum(i == j for i, j in strict.items() if i in a.calls),
               old_unmapped=len(a.p)-len(strict), new_unmapped=len(b.p)-len(strict),
               old_edges_unmapped=a.edges.total()-kept, new_edges_unmapped=b.edges.total()-kept,
               graphson_size_delta=len(blob_b)-len(blob_a),
               graphson_byte_diffs=diff_bytes(blob_a, blob_b),
               map_ms=statistics.median(s[0] for s in samples),
               map_plus_edges_ms=statistics.median(s[1] for s in samples),
               timings_ms=samples, **checks)
    assert len(set(strict.values())) == len(strict)
    return row


def main(work):
    if not __debug__:
        raise RuntimeError("Run without -O")
    stats = json.loads((work / "builds.json").read_text())
    stats["comparisons"] = {}
    for dataset in DATASETS:
        original = sources(dataset, work / "csv.jar")
        rows = stats["runs"][dataset]
        assert list(rows) == list(RUNS)
        a, x, blob_a = read_graph(work, dataset, "base", rows["base"], original)
        pairs = stats["comparisons"][dataset] = {}
        for run in RUNS[1:]:
            b, y, blob_b = read_graph(work, dataset, run, rows[run], original)
            pairs[run] = r = compare(a, b, x, y, blob_a, blob_b)
            if run.startswith("rank"):
                alt = Graph(blob_b, b.data, layout(b.data, run), closure_alias=False)
                altmap, _, _ = match(a, alt)
                r["without_closure_alias"] = {
                    "mapped": len(altmap), "edges": edge_overlap(a, alt, altmap),
                    "changed_source_locals": sum(alt.labels[i] == "LOCAL" and alt.p[i] != b.p[i]
                                                 for i in alt.file)}
                del alt
            print(dataset, run, r["mapped"], r["edges"], r["same_call_id"],
                  r["map_plus_edges_ms"], flush=True)
            del b, blob_b
    (work / "results.json").write_text(json.dumps(stats, indent=2) + "\n")
    for dataset, pairs in stats["comparisons"].items():
        for name, row in pairs.items():
            strict = row["untouched"]["strict"]
            assert strict["false"] == 0 and row["lineage"]["strict"]["nodes"]["false"] == 0
            for tag in row.get("tagged", {}).values():
                assert tag["strict"]["false"] == 0
    tagged = stats["comparisons"]["fixture"]["swap"]["tagged"]
    for group in ("duplicate", "anonymous"):
        assert tagged[group]["position"]["false"] == 2
        assert tagged[group]["strict"]["abstain"] == 2
    assert tagged["overload"]["strict"]["correct"] == 2
    print("Validated exports and negative controls", flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
