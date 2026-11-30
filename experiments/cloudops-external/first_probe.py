"""Measure selection of the next diagnostic probe after reading GetAlerts."""
from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from cloudops_replay import REF

NAMESPACES = {"boutique": "boutique", "trainticket": "train-ticket"}
ACTIONS = (
    "list_pods", "list_services", "list_endpoints", "list_deployments",
    "list_nodes", "list_events", "list_claims", "cluster_config",
    "read_service_logs", "read_recent_logs", "read_app_config", "read_dependencies",
)
FEATURES = (
    "empty_alerts", "http_4xx", "http_5xx", "multiple_targets", "has_named_service",
    "has_node_alert", "latency_or_loss", "has_metric_alert",
)
RESOURCE_ALIASES = {
    alias: plural
    for plural, aliases in {
        "pods": ("pod", "po"), "services": ("service", "svc"),
        "endpoints": ("endpoint", "ep"), "deployments": ("deployment", "deploy"),
        "nodes": ("node",), "events": ("event",),
        "persistentvolumeclaims": ("pvc", "persistentvolumeclaim"),
    }.items()
    for alias in aliases
}
LIST_RESOURCES = {
    "list_pods": "pods", "list_services": "services", "list_endpoints": "endpoints",
    "list_deployments": "deployments", "list_nodes": "nodes", "list_events": "events",
    "list_claims": "persistentvolumeclaims",
}


def alert_context(alert):
    alerts = alert.get("alerts", [])
    targeted_services = Counter()
    texts = []
    for item in alerts:
        if item.get("type") == "Service":
            targeted_services[item["name"]] += 1
        if item.get("entry_service"):
            targeted_services[item["entry_service"]] += item.get("occurrences", 1)
        texts.append(" ".join([item.get("raw_error", ""), *item.get("evidence", [])]))
    text = " ".join(texts)
    target = max(sorted(targeted_services), key=targeted_services.get, default=None)
    features = {
        "empty_alerts": not alerts,
        "http_4xx": bool(re.search(r"\b4\d{2}\s+Client Error\b", text)),
        "http_5xx": bool(re.search(r"\b5\d{2}\s+Server Error\b", text)),
        "multiple_targets": len(targeted_services) > 1,
        "has_named_service": target is not None,
        "has_node_alert": any(item.get("type") == "Node" for item in alerts),
        "latency_or_loss": bool(re.search(r"latency|packet loss|timeout", text, re.I)),
        "has_metric_alert": any(item.get("type") in {"Service", "Node"} for item in alerts),
    }
    return features, target


def next_open_uses(annotation):
    """Apply the published precedence DAG after one observed GetAlerts call."""
    pending = defaultdict(set)
    completed = set()
    for edge in annotation["dependency_edges"]:
        if edge["relation"] != "precedes":
            raise ValueError(f"Unknown dependency relation: {edge}")
        pending[edge["to"]].add(edge["from"])
    for step in annotation["milestones"]:
        if pending[step["id"]]:
            continue
        if any(use["tool_name"] == "GetAlerts" and not use.get("evidence_patterns")
               and not use["arguments"] for use in step["admissible_tool_uses"]):
            completed.add(step["id"])

    return [
        use
        for step in annotation["milestones"]
        if step["id"] not in completed and pending[step["id"]] <= completed
        for use in step["admissible_tool_uses"]
        if use["tool_name"] != "GetAlerts"
    ]


def call_for(action, namespace, target):
    if action in LIST_RESOURCES:
        return "GetResources", {
            "namespace": namespace, "resource_type": LIST_RESOURCES[action], "name": "",
        }
    if action == "cluster_config":
        return "GetClusterConfiguration", {}
    if target is None:
        return None
    if action == "read_service_logs":
        return "GetErrorLogs", {"namespace": namespace, "service_name": target}
    if action == "read_recent_logs":
        return "GetRecentLogs", {"namespace": namespace, "service_name": target}
    if action == "read_app_config":
        return "GetAppYAML", {"app_name": target}
    if action == "read_dependencies":
        return "GetServiceDependencies", {"service_name": target}
    raise ValueError(f"Unknown action: {action}")


def allowed_value(actual, expected):
    if isinstance(expected, list):
        return any(allowed_value(actual, alternative) for alternative in expected)
    if actual == expected:
        return True
    if isinstance(actual, str) and isinstance(expected, str):
        return RESOURCE_ALIASES.get(actual, actual) == RESOURCE_ALIASES.get(expected, expected)
    return False


def assess(call, uses):
    if call is None:
        return False, False, False
    tool, args = call
    same_source = [use for use in uses if use["tool_name"] == tool]
    same_call = matching_uses(call, same_source)
    return bool(same_source), bool(same_call), any(
        not use.get("evidence_patterns") for use in same_call
    )


def matching_uses(call, uses):
    tool, args = call
    return [
        use for use in uses if use["tool_name"] == tool
        and all(key in args and allowed_value(args[key], value)
                for key, value in use["arguments"].items())
    ]


def prepare(source, destination):
    """Project published alerts and annotations from the pinned local checkout."""
    import subprocess
    from cloudops_replay import git_sha

    commit = subprocess.check_output(
        ["git", "-C", str(source), "rev-parse", "HEAD"], text=True
    ).strip()
    if commit != REF:
        raise ValueError(f"Expected Cloud-OpsBench revision {REF}, got {commit}")
    for system, categories in (("boutique", ("codedefect",)),
                               ("trainticket", ("runtime", "startup", "service", "performance"))):
        for category in categories:
            cohort = Path(system) / category
            out_dir = destination / cohort
            out_dir.mkdir(parents=True, exist_ok=True)
            for path in (source / "benchmark" / cohort).iterdir():
                if not path.is_dir() or not path.name.isdecimal():
                    continue
                scope = cohort / path.name
                alert = (path / "raw_data" / "alert.json").read_bytes()
                rubric = (source / "process-label" / scope / "milestone.json").read_bytes()
                result = {"ref": REF, "scope": scope.as_posix(),
                          "alert_sha": git_sha(alert), "milestone_sha": git_sha(rubric),
                          "alert": json.loads(alert), "milestone": json.loads(rubric)}
                (out_dir / f"case-{path.name}.json").write_text(
                    json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
                )


def load_inputs(source):
    cases = []
    for path in sorted(source.rglob("case-*.json")):
        record = json.loads(path.read_bytes())
        if record["ref"] != REF:
            raise ValueError(f"Unpinned input: {path}")
        system, category, _ = record["scope"].split("/")
        features, target = alert_context(record["alert"])
        annotation = record["milestone"]
        namespace = NAMESPACES[system]
        if annotation["case_id"] != record["scope"] or annotation["namespace"] != namespace:
            raise ValueError(f"Mismatched annotation: {path}")
        uses = next_open_uses(annotation)
        calls = {
            action: call_for(action, namespace, target)
            for action in ACTIONS
        }
        cases.append({
            "scope": record["scope"], "system": system, "category": category,
            "fault_type": annotation["result"]["root_cause"], "features": features,
            "target": target, "calls": calls,
            "uses": uses,
            "success": {action: assess(call, uses) for action, call in calls.items()},
            "sources": sorted({use["tool_name"] for use in uses}),
        })
    counts = Counter((c["system"], c["category"]) for c in cases)
    expected = {
        ("boutique", "codedefect"): 98,
        ("trainticket", "runtime"): 96, ("trainticket", "startup"): 24,
        ("trainticket", "service"): 37, ("trainticket", "performance"): 47,
    }
    if counts != expected or len({c["scope"] for c in cases}) != len(cases):
        raise ValueError(f"Unexpected cohort: {counts}")
    return cases


def prefer_action(cases):
    return max(ACTIONS, key=lambda a: sum(c["success"][a][1] for c in cases))


def fit_stump(cases):
    constant = prefer_action(cases)
    best = None, constant, constant
    best_correct = sum(c["success"][constant][1] for c in cases)
    for feature in FEATURES:
        branches = [
            [case for case in cases if case["features"][feature] == value]
            for value in (False, True)
        ]
        if min(map(len, branches)) < 5:
            continue
        left, right = map(prefer_action, branches)
        correct = sum(case["success"][action][1]
                      for branch, action in zip(branches, (left, right)) for case in branch)
        if correct > best_correct:
            best_correct = correct
            best = feature, left, right
    return best


def evaluate_split(split, train, test):
    constant = prefer_action(train)
    feature, left, right = fit_stump(train)
    rows = []
    for case in test:
        selected = {
            "always_list_pods": "list_pods",
            "always_read_alert_target_logs": "read_service_logs",
            "learned_constant": constant,
            "learned_stump": right if feature is not None and case["features"][feature] else left,
        }
        for method, action in selected.items():
            family, args, plain = case["success"][action]
            rows.append({
                "split": split, "case": case["scope"], "category": case["category"],
                "fault_type": case["fault_type"], "policy": method, "action": action,
                "tool": case["calls"][action][0] if case["calls"][action] else "",
                "alert_target": case["target"] or "", "admissible_sources": ";".join(case["sources"]),
                "source_hit": int(family), "argument_hit": int(args),
                "pattern_free_hit": int(plain), "oracle_vocab_hit": int(any(
                    result[1] for result in case["success"].values()
                )),
            })
    return rows, {"train_size": len(train), "test_size": len(test), "constant": constant,
                  "feature": feature, "if_false": left, "if_true": right}


def report(cases, output):
    boutique = [case for case in cases if case["system"] == "boutique"]
    train_ticket = [case for case in cases if case["system"] == "trainticket"]
    splits = [
        ("system_holdout_trainticket", boutique, train_ticket),
        ("system_holdout_boutique", train_ticket, boutique),
    ]
    for category in ("performance", "runtime", "service", "startup"):
        splits.append(
            (f"trainticket_holdout_{category}",
             [case for case in train_ticket if case["category"] != category],
             [case for case in train_ticket if case["category"] == category])
        )
    all_rows = []
    policies = {}
    for split, train, test in splits:
        rows, policies[split] = evaluate_split(split, train, test)
        all_rows.extend(rows)
    groups = defaultdict(list)
    for row in all_rows:
        groups[row["split"], "all", row["policy"]].append(row)
        groups[row["split"], row["category"], row["policy"]].append(row)
    summary = []
    for (split, category, policy), rows in sorted(groups.items()):
        summary.append({"split": split, "category": category, "policy": policy, "cases": len(rows),
                        **{key: sum(row[key] for row in rows) for key in
                           ("source_hit", "argument_hit", "pattern_free_hit", "oracle_vocab_hit")}})
    output.mkdir(parents=True, exist_ok=True)
    (output / "first-probe-summary.json").write_text(json.dumps({
        "source_commit": REF, "policies": policies, "results": summary,
    }, indent=2) + "\n", encoding="utf-8")
    with (output / "first-probe-cases.csv").open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(all_rows[0]))
        writer.writeheader()
        writer.writerows(all_rows)


def check_observation(response, matched_uses):
    if not isinstance(response, str) or not response.strip():
        return False
    for use in matched_uses:
        for pattern in use.get("evidence_patterns", []):
            if pattern["kind"] != "literal":
                raise ValueError(f"Unverified evidence pattern kind: {pattern['kind']}")
            needle = pattern["value"]
            haystack = response
            if "case_sensitive" not in pattern.get("flags", []):
                needle = needle.casefold()
                haystack = haystack.casefold()
            if needle not in haystack:
                break
        else:
            return True
    return False


def has_ready_pod(table, target):
    if target is None:
        return False
    for line in table.splitlines()[1:]:
        fields = line.split()
        if len(fields) < 3 or fields[2] != "Running":
            continue
        pod, ready = fields[:2]
        if pod != target and pod.rsplit("-", 2)[0] != target:
            continue
        match = re.fullmatch(r"(\d+)/(\d+)", ready)
        if match and match[1] == match[2] and int(match[1]) > 0:
            return True
    return False


def validate_replay(cases, probe_directory, output):
    """Audit supplied responses for two concrete broad-scoped probes."""
    audit = []
    for case in cases:
        if case["system"] != "trainticket":
            continue
        id_ = case["scope"].rsplit("/", 1)[-1]
        path = probe_directory / case["system"] / case["category"] / f"case-{id_}.json"
        probe = json.loads(path.read_bytes())
        if probe["ref"] != REF or probe["scope"] != case["scope"]:
            raise ValueError(f"Wrong saved probe response: {path}")
        observed = {}
        accepted = {}
        for action in ("list_pods", "list_endpoints"):
            call = case["calls"][action]
            tool, args = call
            matching_responses = [
                value for name, value in probe["responses"].items()
                if name.startswith(tool + ":") and json.loads(name.partition(":")[2]) == args
            ]
            if len(matching_responses) != 1:
                raise ValueError(f"Missing/ambiguous response for {action} in {path}")
            observed[action] = matching_responses[0]
            accepted[action] = check_observation(
                observed[action], matching_uses(call, case["uses"])
            )
        needs_fallback = bool(case["target"]) and not has_ready_pod(
            observed["list_pods"], case["target"]
        )
        audit.append({
            "case": case["scope"], "category": case["category"],
            "fault_type": case["fault_type"], "alert_target": case["target"] or "",
            "pods_args": int(case["success"]["list_pods"][1]),
            "endpoints_args": int(case["success"]["list_endpoints"][1]),
            "pods_verified": int(accepted["list_pods"]),
            "endpoints_verified": int(accepted["list_endpoints"]),
            "recorded_endpoints_needed": int(needs_fallback),
            "adaptive_replay_hit": int(accepted["list_pods"] or (
                needs_fallback and accepted["list_endpoints"]
            )),
            "two_probe_replay_hit": int(any(accepted.values())),
            "cache_sha": probe["cache_sha"],
        })
    breakdown = {}
    for cohort in sorted({"all", *(row["fault_type"] for row in audit)}):
        selected = [row for row in audit if cohort == "all" or row["fault_type"] == cohort]
        breakdown[cohort] = {
            "cases": len(selected),
            **{key: sum(row[key] for row in selected) for key in (
                "pods_args", "endpoints_args", "pods_verified", "endpoints_verified",
                "recorded_endpoints_needed", "adaptive_replay_hit", "two_probe_replay_hit",
            )},
        }
    (output / "first-probe-observation-audit.json").write_text(
        json.dumps({"source_commit": REF, "by_fault_type": breakdown}, indent=2) + "\n",
        encoding="utf-8",
    )
    with (output / "first-probe-observations.csv").open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(audit[0]))
        writer.writeheader()
        writer.writerows(audit)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--inputs", type=Path, default=Path("action-inputs"))
    parser.add_argument("--output", type=Path, default=Path("results"))
    parser.add_argument("--probe-cache", type=Path)
    args = parser.parse_args()
    if args.source:
        prepare(args.source, args.inputs)
    cases = load_inputs(args.inputs)
    report(cases, args.output)
    if args.probe_cache:
        validate_replay(cases, args.probe_cache, args.output)


if __name__ == "__main__":
    main()
