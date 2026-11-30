"""Reproduce the Cloud-OpsBench application-code service-ranking ablation."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import re
import subprocess
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path
from statistics import mean

REF = "ec1d4f38b952a4dcb057af094290b4d35128c100"
CASE_PATH = Path("benchmark/boutique/codedefect")
PODS = 'GetResources:{"resource_type":"pods","name":"","namespace":"boutique"}'
SIMPLE_TYPES = {"code_missing_parameter", "code_wrong_argument_order", "code_wrong_return"}
LOCAL_ERROR = re.compile(
    r"(?m)^[^\n]*?\b(?:panic:|fatal error:|Traceback \(most recent call last\):|"
    r"Exception in thread|[\w.$]+(?:Exception|Error):)|(?m:^\s+at\s+[\w.$]+\()"
)
RRF_K = 60
SHUFFLES = 32


def keep_signal(key: str) -> bool:
    return key == PODS or key.startswith(
        ("GetErrorLogs:", "GetServiceDependencies:", "GetAlerts:")
    )


def git_sha(data: bytes) -> str:
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def project(source: Path, destination: Path) -> None:
    """Prepare identical reduced inputs from a pinned, local Cloud-OpsBench checkout."""
    commit = subprocess.check_output(
        ["git", "-C", str(source), "rev-parse", "HEAD"], text=True
    ).strip()
    if commit != REF:
        raise ValueError(f"Expected Cloud-OpsBench revision {REF}, got {commit}")
    destination.mkdir(parents=True, exist_ok=True)
    for case in sorted((source / CASE_PATH).iterdir()):
        if not case.is_dir() or not case.name.isdecimal():
            continue
        meta = (case / "metadata.json").read_bytes()
        cache = (case / "tool_cache.json").read_bytes()
        payload = {
            "id": case.name,
            "ref": REF,
            "meta_sha": git_sha(meta),
            "cache_sha": git_sha(cache),
            "meta": json.loads(meta),
            "signals": {key: value for key, value in json.loads(cache).items() if keep_signal(key)},
        }
        (destination / f"case-{case.name}.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )


def reverse(edges, services):
    return {service: {src for src in services if service in edges[src]} for service in services}


def model(inputs):
    summaries, dependencies = {}, {}
    for key, body in inputs.items():
        name, _, raw_args = key.partition(":")
        if name == "GetErrorLogs":
            summaries[json.loads(raw_args)["service_name"]] = body
        if name == "GetServiceDependencies":
            dependencies[json.loads(raw_args)["service_name"]] = body

    services = sorted(summaries)
    callers = dict.fromkeys(services)
    for service in services:
        upstream = re.search(r"(?m)^\[Upstream \(Called By\)\]: (.*)$", dependencies[service])
        if upstream is None:
            raise ValueError(f"No upstream line for {service}")
        callers[service] = set(upstream[1].split(", ")) & set(services)

    restarts = Counter()
    for line in inputs[PODS].splitlines()[1:]:
        fields = line.split()
        if len(fields) >= 5 and fields[3].isdigit():
            pod = fields[0]
            service = next((name for name in services if pod.rsplit("-", 2)[0] == name), None)
            if service:
                restarts[service] += int(fields[3])

    counts = {service: int(summaries[service].get("total_errors", 0)) for service in services}
    rates = {service: float(summaries[service].get("total_error_ratio", 0)) for service in services}
    local = {
        service: sum(
            int(pattern["count"])
            for pattern in summaries[service].get("patterns", [])
            if "rpc error: code" not in pattern["sample"].lower()
            and LOCAL_ERROR.search(pattern["sample"])
        )
        for service in services
    }
    empties = sum(not summary for summary in summaries.values())
    return services, callers, counts, rates, local, restarts, empties


def ppr(edges, prior, steps=32, alpha=0.85):
    total = sum(prior.values())
    if not total:
        return {}
    preference = {node: prior.get(node, 0) / total for node in sorted(edges)}
    scores = preference.copy()
    for _ in range(steps):
        dead = sum(scores[node] for node, targets in edges.items() if not targets)
        nxt = {node: value * (1 - alpha + dead * alpha) for node, value in preference.items()}
        for node in preference:
            targets = edges[node]
            if targets:
                mass = scores[node] * alpha / len(targets)
                for target in sorted(targets):
                    nxt[target] += mass
        scores = nxt
    return {node: round(value, 12) for node, value in scores.items() if value > 0}


def rrf(*sources):
    combined = Counter()
    for scores in sources:
        ranked = sorted(((value, node) for node, value in scores.items() if value > 0), reverse=True)
        low = 1
        for _, group in groupby(ranked, key=lambda item: item[0]):
            tied = [node for _, node in group]
            weight = 1 / (RRF_K + low + (len(tied) - 1) / 2)
            for node in tied:
                combined[node] += weight
            low += len(tied)
    return {node: round(value, 12) for node, value in combined.items()}


def shuffled_edges(edges, services, seed):
    names = services.copy()
    random.Random(seed).shuffle(names)
    remap = dict(zip(services, names))
    return {remap[node]: {remap[other] for other in outgoing} for node, outgoing in edges.items()}


def locate(case):
    services, upstream, counts, rates, local, restarts, empties = model(case["signals"])
    downstream = reverse(upstream, services)
    methods = {
        "error_count": counts,
        "error_rate": rates,
        "local_error_pattern": local,
        "log_rrf": rrf(counts, rates, local),
        "log_rrf_plus_upstream": rrf(counts, rates, local, ppr(upstream, counts)),
        "log_rrf_plus_downstream": rrf(counts, rates, local, ppr(downstream, counts)),
        "uniform_downstream": ppr(downstream, dict.fromkeys(services, 1)),
        "pod_restarts": restarts,
        "log_rrf_plus_restarts": rrf(counts, rates, local, restarts),
    }
    for seed in range(SHUFFLES):
        null_edges = shuffled_edges(downstream, services, seed)
        methods[f"shuffled_downstream_{seed}"] = rrf(counts, rates, local, ppr(null_edges, counts))

    return methods, len(services), sum(map(len, downstream.values())), empties, downstream


def evaluate(rows):
    observed = [row for row in rows if row["rank"] is not None]
    top1 = sum(row["rank"] == 1 for row in observed)
    top3 = sum(row["rank"] <= 3 for row in observed)
    return {
        "cases": len(rows),
        "retrieved": len(observed),
        "top1": top1,
        "top3": top3,
        "top5": sum(row["rank"] <= 5 for row in observed),
        "mrr": round(sum(1 / row["rank"] for row in observed) / len(rows), 4),
        "top1_given_retrieval": round(top1 / len(observed), 4) if observed else None,
        "mean_candidate_count": round(mean(row["candidates"] for row in rows), 3),
    }


def score(source: Path, destination: Path):
    groups = defaultdict(list)
    rows = []
    topologies = set()
    type_rows = defaultdict(list)
    all_case_ranks = {}
    source_files = {}
    for case_path in sorted(source.glob("case-*.json")):
        case = json.loads(case_path.read_bytes())
        if case["ref"] != REF:
            raise ValueError(f"Unexpected source ref in {case_path}")
        methods, n_services, n_edges, empties, downstream = locate(case)
        source_files[case["id"]] = {key: case[key] for key in ("meta_sha", "cache_sha")}
        all_case_ranks[case["id"]] = {}

        # Labels are read only after ranking. They are never inputs to locate().
        label = case["meta"]["result"]
        if label["fault_taxonomy"] != "Application_Code_Defect":
            raise ValueError(f"Unexpected case type in {case_path}")
        target = label["fault_object"].removeprefix("app/")
        category = label["root_cause"]
        topologies.add(tuple((n, tuple(sorted(outgoing))) for n, outgoing in sorted(downstream.items())))
        for method, scores in methods.items():
            ranked = {name: score for name, score in scores.items() if score > 0}
            value = ranked.get(target)
            rank = None if value is None else sum(score >= value for score in ranked.values())
            row = {
                "case": case["id"],
                "fault_type": category,
                "target": target,
                "method": method,
                "rank": rank,
                "candidates": len(ranked),
                "services": n_services,
                "edges": n_edges,
                "empty_log_summaries": empties,
            }
            groups["all", method].append(row)
            if category in SIMPLE_TYPES:
                groups["correctness_subset", method].append(row)
            if not method.startswith("shuffled_"):
                rows.append(row)
                type_rows[category, method].append(row)
                all_case_ranks[case["id"]][method] = rank or n_services + 1

    ids = {int(row["case"]) for row in rows}
    if ids != set(range(1, 99)):
        raise ValueError(f"Expected IDs 1–98, missing {sorted(set(range(1, 99)) - ids)}")
    cohorts = {}
    for cohort in ("all", "correctness_subset"):
        metrics = {
            method: evaluate(selected_rows)
            for (name, method), selected_rows in groups.items()
            if name == cohort and not method.startswith("shuffled_")
        }
        null = [
            evaluate(groups[cohort, f"shuffled_downstream_{seed}"])
            for seed in range(SHUFFLES)
        ]
        metrics["log_rrf_plus_shuffled_downstream"] = {
            f"{metric}_{stat.__name__}": round(stat(row[metric] for row in null), 4)
            for metric in ("top1", "top3", "mrr")
            for stat in (min, mean, max)
        }
        cohorts[cohort] = metrics

    destination.mkdir(parents=True, exist_ok=True)
    details = destination / "case-ranks.csv"
    with details.open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    by_type = [
        {"fault_type": kind, "method": method, **evaluate(selected_rows)}
        for (kind, method), selected_rows in sorted(type_rows.items())
    ]
    with (destination / "fault-type-ranks.csv").open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(by_type[0]))
        writer.writeheader()
        writer.writerows(by_type)

    if len(topologies) == 1:
        graph = {node: outgoing for node, outgoing in next(iter(topologies))}
        (destination / "topology.json").write_text(json.dumps(graph, indent=2) + "\n")
    summary = {
        "source_commit": REF,
        "topologies": len(topologies),
        "case_source_blobs": source_files,
        "correctness_types": sorted(SIMPLE_TYPES),
        "fault_type_counts": dict(sorted(Counter(
            row["fault_type"] for row in rows if row["method"] == "error_count"
        ).items())),
        "cohorts": cohorts,
        "paired_vs_log_rrf": {
            method: {
                "improved": sum(ranks[method] < ranks["log_rrf"] for ranks in all_case_ranks.values()),
                "unchanged": sum(ranks[method] == ranks["log_rrf"] for ranks in all_case_ranks.values()),
                "worse": sum(ranks[method] > ranks["log_rrf"] for ranks in all_case_ranks.values()),
            }
            for method in ("log_rrf_plus_upstream", "log_rrf_plus_downstream", "log_rrf_plus_restarts")
        },
    }
    (destination / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Local checkout of Cloud-OpsBench at the pinned commit")
    parser.add_argument("--inputs", type=Path, default=Path("inputs"))
    parser.add_argument("--output", type=Path, default=Path("results"))
    args = parser.parse_args()
    if args.source:
        project(args.source, args.inputs)
    score(args.inputs, args.output)


if __name__ == "__main__":
    main()
