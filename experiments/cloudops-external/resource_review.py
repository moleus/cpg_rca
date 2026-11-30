"""Replay scope, parser and information source ablations against the pinned snapshots."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re

from resource_transfer import BASE, REF, fetch, predict, rank, rrf, signals

RESOURCE_TYPES = ("pods", "endpoints", "deployments", "nodes")


def canonical_inputs(cache):
    resources, logs = {}, {}
    for key, body in cache.items():
        tool, _, raw = key.partition(":")
        if tool not in ("GetResources", "GetErrorLogs"):
            continue
        args = json.loads(raw)
        if args.get("namespace") != "boutique":
            continue
        if tool == "GetResources" and args.keys() == {"resource_type", "name", "namespace"}:
            if args["name"] == "" and args["resource_type"] in RESOURCE_TYPES:
                resources[args["resource_type"]] = (key, body)
        if tool == "GetErrorLogs" and args.keys() == {"namespace", "service_name"}:
            logs[key] = body
    return resources, logs


def blank_endpoints(body):
    lines = body.splitlines() if isinstance(body, str) else []
    if not lines or lines[0].split() != ["NAME", "ENDPOINTS", "AGE"]:
        return []
    return [fields[0] for line in lines[1:] if len(fields := line.split()) == 2]


def resource_extra(resources):
    body = resources.get("deployments", (None, None))[1]
    deployments = {}
    if isinstance(body, str):
        for line in body.splitlines()[1:]:
            fields = line.split()
            if len(fields) >= 5 and re.fullmatch(r"\d+/\d+", fields[1]):
                desired = int(fields[1].split("/")[1])
                if fields[3].isdigit() and int(fields[3]) < desired:
                    deployments[fields[0]] = 1
    body = resources.get("nodes", (None, None))[1]
    nodes = {}
    if isinstance(body, str):
        for line in body.splitlines()[1:]:
            fields = line.split()
            if len(fields) >= 5 and fields[1].split(",")[0] == "NotReady":
                nodes[fields[0]] = 1
    return deployments, nodes


def prepare(scope):
    path = f"{BASE}/benchmark/boutique/{scope}/"
    cache = fetch(path + "tool_cache.json")
    resources, logs = canonical_inputs(cache)
    canonical = signals(dict([*logs.items(), *(resources[t] for t in ("pods", "endpoints")
                                               if t in resources)]))
    blank = blank_endpoints(resources.get("endpoints", (None, None))[1])
    deployments, nodes = resource_extra(resources)
    return {
        "scope": scope, "meta": fetch(path + "metadata.json")["result"],
        "native": signals(cache), "canonical": canonical, "blank": blank,
        "deployments": deployments, "nodes": nodes, "queries": sorted(resources), "log_calls": len(logs),
    }


def ignored(rows, mode):
    support, empty = Counter(), Counter()
    for row in rows:
        signals = row["canonical" if mode == "ready" else mode]
        support.update(signals["observed"])
        empty.update(set(signals["empty"]) | (set(row["blank"]) if mode == "ready" else set()))
    return {s for s, n in empty.items()
            if n >= .95 * support[s] and support[s] >= .90 * len(rows)}


def review(rows, exclusions):
    details = []
    for row in rows:
        scope, meta = row["scope"], row["meta"]
        kind, _, name = meta["fault_object"].partition("/")
        target = name if kind == "app" else None
        native = predict(row["native"], exclusions["native"])
        strict = predict(row["canonical"], exclusions["canonical"])
        fixed_empty = dict(row["canonical"]["empty"], **dict.fromkeys(row["blank"], 1))
        fixed = predict(dict(row["canonical"], empty=fixed_empty), exclusions["ready"])
        resource_only = rrf(fixed["unready"], fixed["empty"])
        source = "resource" if resource_only else "log_fallback"
        methods = {
            "native_readiness_first": native["readiness_first"],
            "native_rrf_logs": native["rrf_logs"],
            "canonical_rrf_logs": strict["rrf_logs"],
            "canonical_readiness_first": strict["readiness_first"],
            "ready_endpoints_first": fixed["readiness_first"],
            "two_resources_only": resource_only,
            "deployments_only": row["deployments"],
        }
        details.append({
            "scope": scope, "kind": kind, "mechanism": meta["root_cause"],
            "log_calls": row["log_calls"], "queries": row["queries"],
            "source": source, "label_blank_endpoint": target in row["blank"],
            "label_node_notready": kind == "node" and name in row["nodes"],
            "ranks": {k: rank(v, target) for k, v in methods.items()},
        })
    return details


def totals(rows):
    return {
        "n": len(rows),
        "classes": dict(Counter(row["kind"] for row in rows)),
        "calls": {
            "logs_per_case": dict(Counter(row["log_calls"] for row in rows)),
            "resource_availability": dict(Counter(t for row in rows for t in row["queries"])),
        },
        "source": dict(Counter(row["source"] for row in rows)),
        "label_blank_endpoint": sum(row["label_blank_endpoint"] for row in rows),
        "node_target_observed_notready": sum(row["label_node_notready"] for row in rows),
        "top1_top3": {
            k: [sum(0 < (row["ranks"][k] or 99999) <= n for row in rows) for n in (1, 3)]
            for k in rows[0]["ranks"]
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    index = fetch(f"https://api.github.com/repos/LLM4Ops/Cloud-OpsBench/git/trees/{REF}?recursive=1")
    pattern = re.compile(r"benchmark/boutique/([^/]+/[0-9]+)/metadata\.json$")
    scopes = sorted({m[1] for f in index["tree"] if (m := pattern.fullmatch(f["path"]))})
    if index.get("truncated") or len(scopes) != 550:
        raise ValueError("Unexpected source population")
    with ThreadPoolExecutor(max_workers=8) as pool:
        cohort = list(pool.map(prepare, scopes))
    code = [row for row in cohort if row["scope"].startswith("codedefect/")]
    test = [row for row in cohort if not row["scope"].startswith("codedefect/")]
    if (len(code), len(test)) != (98, 452):
        raise ValueError("Unexpected train/test split")
    modes = ("native", "canonical", "ready")
    exclusions = {mode: ignored(code, mode) for mode in modes}
    external = review(test, exclusions)
    code_details = review(code, dict.fromkeys(modes, frozenset()))
    result = {
        "ref": REF, "excluded": {k: sorted(v) for k, v in exclusions.items()},
        "held_out": totals(external), "code": totals(code_details),
        "by_family": {g: totals([r for r in external if r["scope"].startswith(g + "/")])
                      for g in sorted({r["scope"].split("/")[0] for r in external})},
    }
    args.out.write_text(json.dumps({**result, "rows": external + code_details}, indent=2))
    print("RCA_RESOURCE_REVIEW", json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
