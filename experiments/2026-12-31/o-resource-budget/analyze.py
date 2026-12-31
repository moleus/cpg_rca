"""Audit CSVs, recompute summaries, optionally compare an independent run."""
import argparse
import csv
import gzip
import itertools
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

from run import CASE, HERE, K, KEY, LAYOUTS, POLICIES, Q, REPS, VIEWS, check, save, sha


def read(directory, name):
    path = directory / name
    with (gzip.open(path, "rt") if name.endswith(".gz") else path.open()) as file:
        return list(csv.DictReader(file))


def key(row, fields):
    return tuple(row[k] for k in fields)


def grouped(rows, fields):
    groups = defaultdict(list)
    for r in rows:
        groups[key(r, fields)].append(r)
    return groups


def unique(rows, fields):
    index = {key(r, fields): r for r in rows}
    check(len(index) == len(rows), f"duplicates on {fields}")
    return index


def median(seq, scale=1):
    return round(statistics.median(seq) / scale, 4)


def p95(seq):
    return round(sorted(seq)[math.ceil(len(seq)*.95)-1] / 1000, 4)


def mean(rows, field):
    return round(statistics.mean(float(r[field]) for r in rows), 6)


def comparable(directory):
    meta = json.loads((directory / "environment.json").read_text())
    check(meta["dataset"] == "synthetic" and meta["actual_cases"] == 0)
    check(sha(HERE / "graph.cpp") == meta["source_sha256"])
    check(sha(HERE / "run.py") == meta["driver_sha256"])
    graphs = set(itertools.product(map(str, meta["sizes"]), meta["shapes"],
                                   map(str, meta["seeds"])))
    inputs = unique(read(directory, "inputs.csv"), KEY + ["view"])
    builds = unique(read(directory, "builds.csv"), CASE)
    truth = unique(read(directory, "truth.csv"), KEY + ["qid"])
    samples = unique(read(directory, "samples.csv.gz"), CASE + ["qid"])
    check(len(inputs) == len(graphs)*2 and len(builds) == len(graphs)*8)
    check(len(truth) == len(graphs)*Q and len(samples) == len(builds)*Q)
    for graph in graphs:
        calls, full = [inputs[graph+(v,)] for v in VIEWS]
        check(int(calls["edges"]) < int(full["edges"]))
        for k in ("queries_sha256", "features_sha256"):
            check(calls[k] == full[k])
        for v, p in itertools.product(VIEWS, POLICIES):
            left, right = [builds[graph+(v, layout, p)] for layout in LAYOUTS]
            check(left["answers_sha256"] == right["answers_sha256"])
            check(int(right["index_bytes"]) < int(left["index_bytes"]))
            for i in range(Q):
                q = str(i)
                t = truth[graph+(q,)]
                check(int(t["depth"]) == 2*(1+i%4))
                check(int(t["negative"]) == (graph[1]=="islands" and i%5==4))
                a,b = [samples[graph+(v,l,p,q)] for l in LAYOUTS]
                for field in ("scans", "candidates", "top10", "target_in_candidates"):
                    check(a[field] == b[field])
    for s in samples.values():
        t = truth[key(s, KEY + ["qid"])]
        hit = int(t["target"] in s["top10"].split())
        covered = int(s["target_in_candidates"])
        check(0 <= hit <= covered <= 1-int(t["negative"]))
        check(0 <= int(s["candidates"]) <= min(1024, int(s["scans"])))
        check(int(s["scans"]) <= 4096)
        check((int(s["first_ns"]) > 0) == (s["qid"] == "0"))
        top = set(s["top10"].split())
        exact = set(t["exact_top10"].split())
        check(len(top) == min(K, int(s["candidates"])) and len(exact) == K)
        check(t["source"] not in top | exact)
        s.update(hit=hit, depth=t["depth"], negative=t["negative"],
                 recall=len(exact & top) / K, exact_ns=t["exact_ns"],
                 at_limit=int(s["candidates"] == "1024" or s["scans"] == "4096"))
    return inputs, builds, truth, samples


def summarize(directory, data):
    inputs, builds, _, samples = data
    build_rows = []
    fields = ["n", "shape", "view", "layout"]
    for group, rows in sorted(grouped(builds.values(), fields).items()):
        def med(field, scale=1):
            return median((int(r[field]) for r in rows), scale)
        edges = [int(inputs[key(r, KEY+["view"])]["edges"]) for r in rows]
        build_rows.append([*group, len(rows), median(edges), med("build_ns", 1e6),
                           med("index_bytes", 2**20), med("resident_kib", 1024),
                           med("build_hwm_kib", 1024),
                           round(max(int(r["build_hwm_kib"]) for r in rows)/1024, 4)])
    save(directory, "build_summary.csv", fields + ["workers", "edges_median", "build_ms",
         "reserved_mib", "resident_mib", "build_hwm_mib", "max_build_hwm_mib"], build_rows)
    queries = []
    fields += ["policy"]
    for group, rows in sorted(grouped(samples.values(), fields).items()):
        warm = [int(r[f"warm_{i+1}_ns"]) for r in rows for i in range(REPS)]
        initial = [int(r["first_ns"]) for r in rows if r["qid"] == "0"]
        same = [int(r[f"warm_{i+1}_ns"]) for r in rows if r["qid"] == "0" for i in range(REPS)]
        check(min(warm) > 0)
        reachable = [r for r in rows if r["negative"] == "0"]
        queries.append([*group, len(rows), len(reachable), median(initial, 1000),
                        median(same, 1000), median(warm, 1000), p95(warm),
                        median((int(r["exact_ns"]) for r in rows), 1000),
                        mean(rows, "scans"), mean(rows, "candidates"), mean(rows, "at_limit"),
                        mean(rows, "target_in_candidates"), mean(rows, "hit"),
                        mean(reachable, "hit"), mean(rows, "recall")])
    save(directory, "query_summary.csv", fields + ["queries", "reachable", "first_q0_us",
         "warm_q0_us", "warm_p50_us", "warm_p95_us", "exact_scan_p50_us", "mean_scans",
         "mean_candidates", "cap_fraction", "target_coverage", "hit10", "reachable_hit10",
         "knn_recall10"], queries)
    # Layouts are identical on quality. Count each synthetic query only once.
    primary = [r for r in samples.values() if r["layout"] == "csr"]
    for filename, extra in [("by_depth.csv", ["negative", "depth"]), ("by_seed.csv", ["seed"])]:
        fields = ["n", "shape", "view", "policy"] + extra
        stats = []
        for group, rows in sorted(grouped(primary, fields).items()):
            stats.append([*group, len(rows), mean(rows, "target_in_candidates"),
                          mean(rows, "hit"), mean(rows, "recall")])
        save(directory, filename, fields + ["queries", "target_coverage", "hit10",
             "knn_recall10"], stats)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--compare", type=Path)
    args = parser.parse_args()
    data = comparable(args.directory)
    summarize(args.directory, data)
    print("PASS inputs, structure, controls, bounds, layout parity and summaries")
    if args.compare:
        other = comparable(args.compare)
        for group, replay in zip(data, other):
            check(group.keys() == replay.keys())
            for k, row in group.items():
                for field, value in row.items():
                    if not field.endswith(("_ns", "_kib")):
                        check(value == replay[k][field], f"{k} {field} changed")
        print("PASS replay incl. edge hashes, discovery order, truth, predictions and budgets")


if __name__ == "__main__":
    main()
