"""Measure service retrieval and ranking from equal RE3 log windows."""
import argparse
from collections import Counter, defaultdict
import csv
from hashlib import file_digest
import json
from pathlib import Path
import random
import resource
import statistics
import sys
import time

from eval.rca_rank import BASELINES, SIGNALS, fuse, log_scores, profiles, rank_bounds, ranked
from eval.rca_flow_projection import graph_scores

WINDOW = 300


def load_windows(parquet, start):
    import pyarrow.parquet as pq

    table = pq.read_table(parquet, columns=["timestamp", "container_name", "message"],
                          filters=[("timestamp", ">=", start - WINDOW),
                                   ("timestamp", "<", start + WINDOW)])
    sides = [Counter(), Counter()]
    for ts, service, message in zip(*(table[col].to_pylist() for col in table.column_names)):
        if service:
            sides[ts >= start][service, message] += 1
    return [[(svc, msg, count) for (svc, msg), count in side.items()] for side in sides]


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def extract(dataset, catalog, offset):
    with (dataset / "cases.csv").open(newline="") as stream:
        cases = list(csv.DictReader(stream))
    case_ids = set()
    for case in cases:
        name, dataset_name = case["case"], case["dataset"]
        if name in case_ids:
            raise ValueError(f"duplicate case: {name}")
        case_ids.add(name)
        path = dataset / name / "logs.parquet"
        before, after = load_windows(path, int(case["inject_time"]) + offset)
        baseline = log_scores(profiles(before, after))
        support = graph_scores(catalog, before, after) if dataset_name == "RE3-OB" else ({}, {}, {})
        # Keep numeric features and source references only. No raw log payload.
        yield {"case": name, "dataset": dataset_name, "fault": case["fault"],
               "label": case["root_cause_service"], "offset_seconds": offset, "input_sha256": digest(path),
               "logs": {method: {s: v for s, v in values.items() if v > 0}
                        for method, values in baseline.items()},
               "all_rpc": support[0], "scoped_rpc": support[1], "witnesses": support[2]}


def recipe(row):
    logs = row["logs"]
    direct = [logs[name] for name in SIGNALS]
    scores = {name: logs[name] for name in BASELINES}
    scores.update(stack_first={s: logs["stack_change"].get(s, 0) +
                               logs["error_count"].get(s, 0) / (1 + logs["error_count"].get(s, 0))
                               for s in logs["error_count"] | logs["stack_change"]},
                  logs_rrf=fuse(direct))
    if row["dataset"] == "RE3-OB":
        scores.update(all_rpc_only=row["all_rpc"], scoped_rpc_only=row["scoped_rpc"],
                      logs_all_rpc=fuse([*direct, row["all_rpc"]]),
                      logs_scoped_rpc=fuse([*direct, row["scoped_rpc"]]))
    return scores


def shuffled_control(rows, catalog):
    """Permute RPC target identities with fixed seeds, keeping all symptom strengths."""
    names = sorted(catalog)
    observed = [row for row in rows if row["dataset"] == "RE3-OB"]
    top1 = []
    for seed in range(16):
        shuffled = names.copy()
        random.Random(seed).shuffle(shuffled)
        permutation = dict(zip(names, shuffled))
        hits = 0
        for row in observed:
            fused = fuse([*(row["logs"][name] for name in SIGNALS),
                          {permutation[s]: v for s, v in row["scoped_rpc"].items()}])
            hits += (rank_bounds(fused, row["label"]) or (0, 0))[1] == 1
        top1.append(hits)
    return {"cases": len(observed), "seeds": list(range(16)), "top1_certain": top1}


def case_packet(row, budget):
    method = "logs_scoped_rpc" if row["dataset"] == "RE3-OB" else "logs_rrf"
    scores = recipe(row)[method]
    candidates = []
    tied_at_budget = False
    for group in ranked(scores):
        if len(candidates) + len(group["services"]) > budget:
            tied_at_budget = len(candidates) < budget
            break
        for service in group["services"]:
            static = row["witnesses"].get(service, [])[:3]
            if static:
                rpcs = sorted({route["rpc"].rsplit(".", 1)[-1]
                               for link in static for route in link["routes"]})
                check = "Check RPC status on a correlated request: " + ", ".join(rpcs)
            elif row["logs"]["stack_change"].get(service):
                check = "Inspect the first owned stack frame and its original exception."
            else:
                check = "Check request volume and collector health, then compare errors before and after."
            candidates.append({"service": service,
                               "log_signals": {s: row["logs"][s][service] for s in SIGNALS
                                               if service in row["logs"][s]},
                               "static_routes": static, "next_check": check})
    return {"score_semantics": "inspection priority", "candidate_budget": budget,
            "tied_at_budget": tied_at_budget, "candidates": candidates}



def score(rows, budget):
    groups = defaultdict(list)
    for row in rows:
        scores_by_method = recipe(row)
        pool = {s for s in scores_by_method["logs_rrf"]
                if rank_bounds(scores_by_method["logs_rrf"], s)[1] <= budget}
        for method, scores in scores_by_method.items():
            label = row["label"]
            rank = rank_bounds(scores, label)
            # Fixed-pool reranking. Candidates with zero votes remain tied at the bottom.
            shared = {s: scores.get(s, 0) for s in pool}
            within = 1 + sum(score > shared[label] for score in shared.values()) if label in pool else None
            within_worst = sum(score >= shared[label] for score in shared.values()) if label in pool else None
            groups[row["dataset"], method].append({
                "case": row["case"], "positive_candidates": len(scores),
                "rank": rank, "fixed_pool_rank": [within, within_worst] if within else None,
            })
    details = {}
    for (dataset, method), cases in sorted(groups.items()):
        bounds = [row["rank"] for row in cases if row["rank"]]
        fixed = [row["fixed_pool_rank"] for row in cases if row["fixed_pool_rank"]]
        n = len(cases)
        summary = {
            "cases": n,
            "positive_candidate_recall": len(bounds),
            "median_positive_candidates": statistics.median(r["positive_candidates"] for r in cases),
            "top1_certain": sum(hi <= 1 for _, hi in bounds),
            "top3_certain": sum(hi <= 3 for _, hi in bounds),
            "top3_possible": sum(lo <= 3 for lo, _ in bounds),
            "retrieval_at_budget_certain": sum(hi <= budget for _, hi in bounds),
            "retrieval_at_budget_possible": sum(lo <= budget for lo, _ in bounds),
            "mrr_pessimistic": round(sum(1 / hi for _, hi in bounds) / n, 5),
            "fixed_pool_found": len(fixed),
            "conditional_fixed_pool_top1_certain": sum(hi == 1 for _, hi in fixed),
            "conditional_fixed_pool_mrr_pessimistic": (
                round(sum(1 / hi for _, hi in fixed) / len(fixed), 5) if fixed else None),
            "per_case": cases,
        }
        details.setdefault(dataset, {})[method] = summary
    return {"window_seconds": WINDOW, "budget": budget, "datasets": details}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profiles", type=Path, help="numeric feature JSONL; written with --extract")
    parser.add_argument("--extract", type=Path, help="dataset directory containing cases.csv")
    parser.add_argument("--catalog", type=Path, help="RPC projection, used during extraction")
    parser.add_argument("--budget", type=int, default=5)
    parser.add_argument("--offset", type=int, default=0, help="seconds added to the injection time")
    parser.add_argument("--case", help="emit an agent packet for one case without the label")
    args = parser.parse_args()
    if args.budget < 1:
        parser.error("--budget must be positive")
    started = time.perf_counter()
    catalog = json.loads(args.catalog.read_text()) if args.catalog else None
    if args.extract:
        if catalog is None:
            parser.error("--extract requires --catalog")
        rows = list(extract(args.extract, catalog, args.offset))
        with args.profiles.open("w", encoding="utf-8") as stream:
            for row in rows:
                stream.write(json.dumps(row, separators=(",", ":"), sort_keys=True) + "\n")
    else:
        with args.profiles.open(encoding="utf-8") as stream:
            rows = [json.loads(line) for line in stream]
    if not rows:
        parser.error("no benchmark cases")
    if args.case:
        for row in rows:
            if row["case"] == args.case:
                print(json.dumps(case_packet(row, args.budget), indent=2, sort_keys=True))
                return
        parser.error(f"unknown case: {args.case}")
    offsets = {row["offset_seconds"] for row in rows}
    if len(offsets) != 1:
        parser.error("profiles must have a single offset")
    start = time.perf_counter()
    report = score(rows, args.budget)
    report["offset_seconds"] = offsets.pop()
    report["scoring_seconds"] = time.perf_counter() - start
    if catalog:
        report["shuffled_rpc_control"] = shuffled_control(rows, catalog)
    report["wall_seconds"] = time.perf_counter() - started
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    report["peak_rss_bytes"] = peak if sys.platform == "darwin" else peak * 1024
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
