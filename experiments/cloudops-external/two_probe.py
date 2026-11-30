"""Replay two budgeted observations and score newly established evidence milestones."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from cloudops_replay import REF
from first_probe import NAMESPACES, alert_context, matching_uses

PREREGISTERED = "2009c5db7841f3098171451608fd8f20abcbf5266b9bd35b09881b9d8dc75b35"
ACTIONS = ("endpoints", "deployments", "candidate_logs", "stop")
FEATURES = ("table_missing", "unique_candidate", "any_restarts", "multiple_candidates")
PROBE_TYPES = ("pods", "endpoints", "deployments")
EXPECTED_COUNTS = {
    ("boutique", "codedefect"): 98,
    ("trainticket", "runtime"): 96, ("trainticket", "startup"): 24,
    ("trainticket", "service"): 37, ("trainticket", "performance"): 47,
}


def resource(kind, namespace):
    return "GetResources", {"resource_type": kind, "name": "", "namespace": namespace}


def logs(namespace, name):
    return "GetErrorLogs", {"namespace": namespace, "service_name": name}


def cache_key(call):
    name, args = call
    return name, json.dumps(args, sort_keys=True, separators=(",", ":"))


def pod_signals(observation):
    """Extract observations available to a policy without looking at rubric labels."""
    lines = observation.splitlines() if isinstance(observation, str) else []
    rows = []
    if lines and lines[0].split()[:4] == ["NAME", "READY", "STATUS", "RESTARTS"]:
        for line in lines[1:]:
            fields = line.split()
            if len(fields) < 4:
                continue
            name, ready, status, restarts = fields[:4]
            match = re.fullmatch(r"(\d+)/(\d+)", ready)
            if match is None or not restarts.isdecimal():
                continue
            not_ready = status != "Running" or int(match[1]) < int(match[2])
            restart_count = int(restarts)
            if not_ready or restart_count:
                score = (restart_count > 0, not_ready, restart_count)
                rows.append((score, name))

    chosen = None
    if rows:
        highest = max(score for score, _ in rows)
        leaders = [name for score, name in rows if score == highest]
        if len(leaders) == 1:
            pod = leaders[0]
            match = re.fullmatch(r"(.+)-[a-z0-9]{6,12}-[a-z0-9]{5}", pod)
            if match is None:
                match = re.fullmatch(r"(.+)-\d+", pod)
            if match:
                chosen = match[1]
    return {
        "table_missing": not lines or lines[0].split()[:4] != ["NAME", "READY", "STATUS", "RESTARTS"],
        "unique_candidate": chosen is not None,
        "any_restarts": any(score[0] for score, _ in rows),
        "multiple_candidates": len(rows) > 1,
    }, chosen


def match_pattern(pattern, observation):
    if pattern.get("manual_review_required"):
        return None
    text = observation if isinstance(observation, str) else json.dumps(
        observation, ensure_ascii=False, sort_keys=True
    )
    flags = pattern.get("flags", [])
    kind = pattern["kind"]
    if kind == "literal":
        needle = str(pattern["value"])
        return needle in text if "case_sensitive" in flags else needle.casefold() in text.casefold()
    if kind == "regex":
        options = re.DOTALL
        if "case_sensitive" not in flags:
            options |= re.IGNORECASE
        if "multiline" in flags:
            options |= re.MULTILINE
        return re.search(str(pattern["value"]), text, options) is not None
    if kind == "json_path":
        value = observation
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except json.JSONDecodeError:
                return False
        for part in (pattern.get("path") or str(pattern.get("value", ""))).split("."):
            if isinstance(value, dict) and part in value:
                value = value[part]
            elif isinstance(value, list) and part == "*":
                break
            elif isinstance(value, list) and part.isdecimal() and int(part) < len(value):
                value = value[int(part)]
            else:
                return False
        if pattern.get("equals") is not None:
            return value == pattern["equals"]
        if pattern.get("contains") is not None:
            needle = pattern["contains"]
            return needle in value if isinstance(value, list) else (
                str(needle).casefold() in str(value).casefold()
            )
        return bool(value)
    return None


def informative(observation):
    if isinstance(observation, str):
        return bool(observation.strip())
    return bool(observation)


def advance(annotation, already, call, observation):
    if call is None or not informative(observation):
        return set(), False
    dependencies = defaultdict(set)
    for edge in annotation["dependency_edges"]:
        if edge["relation"] != "precedes":
            raise ValueError(f"Unrecognized dependency order: {edge}")
        dependencies[edge["to"]].add(edge["from"])
    gained = set()
    unsupported = False
    for step in annotation["milestones"]:
        id_ = step["id"]
        if id_ in already or not dependencies[id_] <= already:
            continue
        if step.get("admissible_evidence_groups"):
            unsupported = True
        for use in matching_uses(call, step["admissible_tool_uses"]):
            checks = [match_pattern(pattern, observation)
                      for pattern in use.get("evidence_patterns", [])]
            if None in checks:
                unsupported = True
            if all(checks):
                gained.add(id_)
                break
    return gained, unsupported


def second_call(action, namespace, pod):
    if action in PROBE_TYPES:
        return resource(action, namespace)
    if action == "candidate_logs" and pod is not None:
        return logs(namespace, pod)
    return None


def alert_choice(namespace, observation):
    features, service = alert_context(observation if isinstance(observation, dict) else {})
    if features["http_4xx"]:
        return resource("endpoints", namespace)
    if features["http_5xx"] and service:
        return logs(namespace, service)
    return resource("pods", namespace)


def assess_plan(case, first, choose_second, *, hide_first=False):
    first_observation = None if hide_first else case["cache"].get(cache_key(first))
    next_step = choose_second(first_observation)
    # No second cache response is read before choose_second has returned its action.
    second_observation = (case["cache"].get(cache_key(next_step)) if next_step is not None else None)
    a, unsupported_a = advance(case["rubric"], set(), first, first_observation)
    b, unsupported_b = advance(case["rubric"], a, next_step, second_observation)
    first_signals = len(a) if first[0] != "GetAlerts" else 0
    second_signals = len(b) if next_step is not None and next_step[0] != "GetAlerts" else 0
    return {
        "first": cache_key(first)[0] + ":" + cache_key(first)[1],
        "second": (cache_key(next_step)[0] + ":" + cache_key(next_step)[1]
                   if next_step is not None else "stop"),
        "calls": 1 + (next_step is not None), "first_new_non_alert": first_signals,
        "second_new_non_alert": second_signals, "verified_non_alert": first_signals + second_signals,
        "distinct_rubric_milestones": len(a | b), "unsupported": int(unsupported_a or unsupported_b),
        "first_unavailable": int(first_observation is None),
        "second_unavailable": int(next_step is not None and second_observation is None),
        "second_uninformative": int(next_step is not None and not informative(second_observation)),
    }


def policies(case):
    namespace = case["namespace"]
    pods, endpoints, alerts = (resource("pods", namespace), resource("endpoints", namespace),
                               ("GetAlerts", {}))

    def pod_choice(observation):
        _, candidate = pod_signals(observation)
        if candidate is not None:
            return logs(namespace, candidate)
        return endpoints

    return {
        "fixed_pods_endpoints": assess_plan(case, pods, lambda _: endpoints),
        "fixed_endpoints_pods": assess_plan(case, endpoints, lambda _: pods),
        "fixed_alerts_pods": assess_plan(case, alerts, lambda _: pods),
        "adaptive_pods": assess_plan(case, pods, pod_choice),
        "adaptive_alerts": assess_plan(case, alerts, lambda obs: alert_choice(namespace, obs)),
        "adaptive_pods_hidden_first": assess_plan(case, pods, pod_choice, hide_first=True),
    }


def load_cases(annotations, projections):
    cases = []
    for path in sorted(annotations.rglob("case-*.json")):
        annotation = json.loads(path.read_bytes())
        scope = annotation["scope"]
        system, category, _ = scope.split("/")
        projection = json.loads((projections / path.relative_to(annotations)).read_bytes())
        if projection["ref"] != REF or annotation["ref"] != REF or projection["scope"] != scope:
            raise ValueError(f"Inconsistent benchmark provenance: {scope}")
        cache = {}
        for raw_key, value in projection["responses"].items():
            tool, _, encoded = raw_key.partition(":")
            key = cache_key((tool, json.loads(encoded) if encoded else {}))
            if key in cache and cache[key] != value:
                raise ValueError(f"Duplicate cache key with different values: {scope} {key}")
            cache[key] = value
        ns = NAMESPACES[system]
        case = {
            "scope": scope, "system": system, "category": category, "namespace": ns,
            "cache": cache, "rubric": annotation["milestone"],
            "cache_sha": projection["cache_sha"],
        }
        cases.append(case)
    if Counter((c["system"], c["category"]) for c in cases) != EXPECTED_COUNTS:
        raise ValueError("Missing or duplicated replay cohort")
    if len(cases) != len({c["scope"] for c in cases}):
        raise ValueError("Multiple annotations for the same case")
    return cases


def training_row(case):
    """Derive target utilities only for examples in the training split."""
    namespace = case["namespace"]
    first = resource("pods", namespace)
    features, candidate = pod_signals(case["cache"].get(cache_key(first)))
    utility = {}
    for action in ACTIONS:
        following = second_call(action, namespace, candidate)
        utility[action] = assess_plan(case, first, lambda _: following)["second_new_non_alert"]
    return {"probe_features": features, "train_only_gain": utility}


def choose_constant(cases):
    return max(ACTIONS, key=lambda a: sum(c["train_only_gain"][a] for c in cases))


def fit_stump(cases):
    cases = [training_row(case) for case in cases]
    constant = choose_constant(cases)
    best = None, constant, constant
    best_correct = sum(c["train_only_gain"][constant] for c in cases)
    for feature in FEATURES:
        branches = [
            [case for case in cases if case["probe_features"][feature] == value]
            for value in (False, True)
        ]
        if min(map(len, branches)) < 5:
            continue
        left, right = map(choose_constant, branches)
        correct = sum(case["train_only_gain"][action]
                      for branch, action in zip(branches, (left, right)) for case in branch)
        if correct > best_correct:
            best_correct = correct
            best = feature, left, right
    return best


def trained_plan(test, model):
    ns = test["namespace"]
    feature, left, right = model

    def choose(observation):
        features, candidate = pod_signals(observation)
        action = right if feature is not None and features[feature] else left
        return second_call(action, ns, candidate)

    return assess_plan(test, resource("pods", ns), choose)


def report(cases, output):
    rows = []

    def result(case, split, label, score):
        return {
            "case": case["scope"], "system": case["system"], "category": case["category"],
            "fault_type": case["rubric"]["result"]["root_cause"], "cache_sha": case["cache_sha"],
            "split": split, "policy": label, **score,
        }

    fixed = {case["scope"]: policies(case) for case in cases}
    for case in cases:
        for name, score in fixed[case["scope"]].items():
            rows.append(result(case, "fixed_rules", name, score))

    boutique = [case for case in cases if case["system"] == "boutique"]
    train_ticket = [case for case in cases if case["system"] == "trainticket"]
    splits = {
        "system_holdout_trainticket": (boutique, train_ticket),
        "system_holdout_boutique": (train_ticket, boutique),
    }
    for category in ("performance", "runtime", "service", "startup"):
        splits[f"trainticket_holdout_{category}"] = (
            [case for case in train_ticket if case["category"] != category],
            [case for case in train_ticket if case["category"] == category],
        )
    learned = {}
    for split, (train, test) in splits.items():
        feature, left, right = fit_stump(train)
        learned[split] = {"train": len(train), "test": len(test), "feature": feature,
                          "if_false": left, "if_true": right}
        for case in test:
            predeclared = ("fixed_pods_endpoints", "fixed_endpoints_pods", "fixed_alerts_pods")
            for name in predeclared:
                rows.append(result(case, split, name, fixed[case["scope"]][name]))
            rows.append(result(case, split, "trained_pod_stump", trained_plan(case, (feature, left, right))))

    groups = defaultdict(list)
    for row in rows:
        groups[row["split"], "all", row["policy"]].append(row)
        groups[row["split"], row["system"], row["policy"]].append(row)
        if row["fault_type"] == "deployment_zero_replicas":
            groups[row["split"], "deployment_zero_replicas", row["policy"]].append(row)
    summary = []
    for (split, cohort, name), selected in sorted(groups.items()):
        summary.append({
            "split": split, "cohort": cohort, "policy": name, "cases": len(selected),
            "cases_with_first_evidence": sum(r["first_new_non_alert"] > 0 for r in selected),
            "cases_with_new_evidence_second": sum(r["second_new_non_alert"] > 0 for r in selected),
            "cases_with_any_nonalert_evidence": sum(r["verified_non_alert"] > 0 for r in selected),
            "second_action_sources": dict(sorted(Counter(
                r["second"].split(":", 1)[0] for r in selected
            ).items())),
            **{name_: sum(r[name_] for r in selected) for name_ in (
                "calls", "verified_non_alert", "unsupported", "first_unavailable",
                "second_unavailable", "second_uninformative", "distinct_rubric_milestones",
            )},
        })

    output.mkdir(parents=True, exist_ok=True)
    (output / "two-probe-summary.json").write_text(json.dumps({
        "source_commit": REF, "preregister_sha256": PREREGISTERED,
        "trained": learned, "summary": summary,
    }, indent=2) + "\n", encoding="utf-8")
    with (output / "two-probe-cases.csv").open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--annotations", type=Path, default=Path("action-inputs"))
    parser.add_argument("--projections", type=Path, default=Path("two-probe-inputs"))
    parser.add_argument("--output", type=Path, default=Path("results"))
    args = parser.parse_args()
    protocol = Path(__file__).with_name("PREREGISTER-TWO-PROBE.md").read_bytes()
    if hashlib.sha256(protocol).hexdigest() != PREREGISTERED:
        raise ValueError("The preregistration document changed")
    report(load_cases(args.annotations, args.projections), args.output)


if __name__ == "__main__":
    main()
