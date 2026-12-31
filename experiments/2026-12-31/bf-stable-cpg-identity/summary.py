"""Print the compact result table and check all published aggregate invariants."""
from pathlib import Path
import json
from statistics import median
import sys
from inputs import DATASETS, RUNS, digest


def show(path):
    doc = json.loads(path.read_text())
    assert doc["classpath_sha256"] == digest(Path("runtime.sha256").read_bytes())
    for name in DATASETS:
        rows, pairs = doc["runs"][name], doc["comparisons"][name]
        assert list(rows) == list(RUNS) and list(pairs) == list(RUNS[1:])
        assert len({rows[r]["source_sha256"] for r in RUNS[:7]}) == 1
        assert len({r["source_sha256"] for r in rows.values()}) == 3
        print(name, "baseline", rows["base"]["nodes"], rows["base"]["edges"], rows["base"]["calls"])
        print("run strictV strictE strictCalls idCalls exactV exactE rawV rawE byteDiff rawEdges withSerial")
        for run, r in pairs.items():
            u, n = r["untouched"], r["numeric"]
            assert r["mapped"] + r["old_unmapped"] == rows["base"]["nodes"]
            assert r["edges"] + r["old_edges_unmapped"] == rows["base"]["edges"]
            assert r["mapped"] + r["new_unmapped"] == rows[run]["nodes"]
            assert r["edges"] + r["new_edges_unmapped"] == rows[run]["edges"]
            assert u["strict"]["correct"] == u["reference_nodes"] == u["source_nodes"]
            assert u["strict"]["correct_edges"] == u["reference_edges"] == u["source_edges"]
            assert u["strict"]["correct_calls"] == u["reference_calls"]
            assert r["lineage"]["strict"]["nodes"]["false"] == 0
            assert n["common_raw_endpoint_edges"] >= n["common_raw_edges_including_export_id"]
            assert len(r["timings_ms"]) == 5
            print(run, r["mapped"], r["edges"], r["calls"], r["same_call_id"],
                  u["strict"]["correct"], u["strict"]["correct_edges"], u["raw"]["correct"],
                  u["raw"]["correct_edges"], r["graphson_byte_diffs"],
                  n["common_raw_endpoint_edges"], n["common_raw_edges_including_export_id"])
        for series, keys in [(rows, ["compile_ms", "parse_ms", "export_ms", "decode_ms"]),
                             (pairs, ["map_ms", "map_plus_edges_ms"])]:
            for k in keys:
                v = [r[k] for r in series.values()]
                print(k, "min/median/max", min(v), round(median(v), 3), max(v))
        print("max Java RSS KiB", max(r[k] for r in rows.values() for k in r if k.endswith("_rss_kib")))


if __name__ == "__main__":
    show(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("results.json"))
