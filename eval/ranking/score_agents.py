"""Validate and score saved blind agent responses; do not generate diagnoses."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import mean, median


def optional_statistic(function, values):
    values = list(values)
    return function(values) if values else None


def read_timing(path):
    """Accept both timing schemas. Invalid or absent measurements remain unknown."""
    if not path.exists():
        return {"wall_seconds": None, "timing_status": "missing", "timing_errors": []}
    try:
        timing = json.loads(path.read_text())
        if not isinstance(timing, dict):
            raise ValueError("Timing must be an object")
        value = timing.get("elapsed_wall_seconds", timing.get("elapsed_seconds"))
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            raise ValueError("Timing requires a finite nonnegative elapsed duration")
        return {"wall_seconds": value, "timing_status": "valid", "timing_errors": []}
    except (OSError, ValueError, TypeError, OverflowError) as error:
        return {"wall_seconds": None, "timing_status": "invalid",
                "timing_errors": [f"{type(error).__name__}: {str(error)[:300]}"]}


def all_ids(value):
    result = set()
    if isinstance(value, dict):
        if isinstance(value.get("evidence_id"), str):
            result.add(value["evidence_id"])
        for item in value.values():
            result.update(all_ids(item))
    elif isinstance(value, list):
        for item in value:
            result.update(all_ids(item))
    return result


def validate_response(response, packet):
    errors = []
    if not isinstance(response, dict):
        return ["Response is not an object"]
    if set(response) != {"case_id", "incident_detected", "summary", "ranking"}:
        errors.append("Response fields differ from the fixed schema")
    if response.get("case_id") != packet["case_id"]:
        errors.append("Wrong case ID")
    decision = response.get("incident_detected")
    if not (isinstance(decision, bool) or decision == "unknown"):
        errors.append("Invalid incident decision")
    ranks = response.get("ranking")
    if not isinstance(ranks, list) or len(ranks) > 3:
        return errors + ["Ranking must be a list of zero to three services"]
    if decision is False and ranks:
        errors.append("A negative incident decision must have an empty ranking")
    ids, seen = all_ids(packet), set()
    for rank in ranks:
        if not isinstance(rank, dict):
            errors.append("Rank entry is not an object")
            continue
        if set(rank) != {"service", "evidence_ids", "reason", "gaps", "next_checks"}:
            errors.append("Rank fields differ from the fixed schema")
        service = rank.get("service")
        if service not in packet["candidate_services"] or service in seen:
            errors.append("Unknown or repeated service")
        seen.add(service)
        citations = rank.get("evidence_ids")
        if not isinstance(citations, list) or not citations or any(c not in ids for c in citations):
            errors.append("Missing or unknown evidence ID")
        for field in ("gaps", "next_checks"):
            if not isinstance(rank.get(field), list) or not rank[field] or any(not isinstance(x, str) or not x.strip() for x in rank[field]):
                errors.append(f"Missing {field}")
        if not isinstance(rank.get("reason"), str) or not rank["reason"].strip():
            errors.append("Missing reason")
    if not isinstance(response.get("summary"), str) or not response["summary"].strip():
        errors.append("Missing summary")
    cited_in_text = set(re.findall(r"\b(?:log|service|code)_[a-f0-9]+\b", json.dumps(response)))
    if cited_in_text - ids:
        errors.append("Unknown evidence ID in response text")
    return errors


def score_trial(response, packet, label, validation_errors):
    usable = response is not None and not validation_errors
    ranking = [x["service"] for x in response["ranking"]] if usable else []
    decision = response["incident_detected"] if usable else None
    truth = label["root_cause_service"]
    rank = ranking.index(truth) + 1 if truth in ranking else None
    return {"available": response is not None, "valid": usable, "errors": validation_errors,
            "is_fault": label["is_fault"], "root_cause_service": truth,
            "incident_detected": decision, "ranking": ranking,
            "ac1": int(rank == 1) if label["is_fault"] else None,
            "ac3": int(rank is not None) if label["is_fault"] else None,
            "mrr": (1 / rank if rank else 0) if label["is_fault"] else None}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packets", type=Path, required=True)
    parser.add_argument("--responses", type=Path, required=True)
    parser.add_argument("--answers", type=Path, required=True)
    parser.add_argument("--selection", type=Path, default=Path("eval/ranking/agent-subset-protocol.json"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    selected = json.loads(args.selection.read_text())["case_ids"]
    labels = {a["case_id"]: a for a in json.loads(args.answers.read_text())["answers"]}
    if len(set(selected)) != len(selected) or set(selected) - set(labels):
        raise ValueError("Invalid case selection")
    results, provenance = {}, []
    for condition in ("logs", "code"):
        results[condition] = {}
        for case_id in selected:
            packet_path = args.packets / condition / f"{case_id}.json"
            packet = json.loads(packet_path.read_text())
            response_path = args.responses / f"{condition}_{case_id}.json"
            response, errors = None, []
            if response_path.exists():
                try:
                    response = json.loads(response_path.read_text())
                    errors = validate_response(response, packet)
                except (ValueError, TypeError) as exc:
                    errors = [str(exc)]
            else:
                errors = ["Missing response"]
            result = score_trial(response, packet, labels[case_id], errors)
            result["input_bytes"] = packet_path.stat().st_size
            timing = response_path.with_suffix(".timing.json")
            result.update(read_timing(timing))
            result["response_present"] = response_path.is_file()
            result["attempt_observed"] = result["response_present"] or result["timing_status"] == "valid"
            results[condition][case_id] = result
            provenance.append({"case_id": case_id, "condition": condition,
                               "packet_sha256": hashlib.sha256(packet_path.read_bytes()).hexdigest(),
                               "response_sha256": hashlib.sha256(response_path.read_bytes()).hexdigest() if response_path.exists() else None})
    aggregate = {}
    for condition, cases in results.items():
        faults, controls = [x for x in cases.values() if x["is_fault"]], [x for x in cases.values() if not x["is_fault"]]
        aggregate[condition] = {
            "trials": len(cases), "valid_trials": sum(x["valid"] for x in cases.values()),
            "attempted_trials_observed": sum(x["attempt_observed"] for x in cases.values()),
            "missing_responses": sum(not x["response_present"] for x in cases.values()),
            "fault_cases": len(faults), "control_cases": len(controls),
            "ac1": optional_statistic(mean, (x["ac1"] for x in faults)),
            "ac3": optional_statistic(mean, (x["ac3"] for x in faults)),
            "mrr": optional_statistic(mean, (x["mrr"] for x in faults)),
            "fault_incident_true": sum(x["incident_detected"] is True for x in faults),
            "control_incident_true": sum(x["incident_detected"] is True for x in controls),
            "control_incident_false": sum(x["incident_detected"] is False for x in controls),
            "control_unknown": sum(x["incident_detected"] == "unknown" for x in controls),
            "control_unavailable_decisions": sum(x["incident_detected"] is None for x in controls),
            "control_nonempty_ranking": sum(bool(x["ranking"]) for x in controls),
            "median_input_bytes": optional_statistic(median, (x["input_bytes"] for x in cases.values())),
            "median_wall_seconds": optional_statistic(
                median, (x["wall_seconds"] for x in cases.values() if x["wall_seconds"] is not None),
            ),
        }
    planned_contexts = sum(len(cases) for cases in results.values())
    observed_attempts = sum(x["attempt_observed"] for cases in results.values() for x in cases.values())
    valid_pairs = [case_id for case_id in selected
                   if all(results[condition][case_id]["valid"] for condition in ("logs", "code"))]
    payload = {
        "aggregate": aggregate, "per_case": results, "provenance": provenance,
        "selection_sha256": hashlib.sha256(args.selection.read_bytes()).hexdigest(),
        "paired_valid_cases": len(valid_pairs),
        "paired_rankings_equal": (
            all(results["logs"][c]["ranking"] == results["code"][c]["ranking"] for c in selected)
            if selected and len(valid_pairs) == len(selected) else None
        ),
        "execution": {
            "contexts": observed_attempts, "contexts_planned": planned_contexts,
            "contexts_attempted": observed_attempts,
            "contexts_attempt_unobserved": planned_contexts - observed_attempts,
            "context_count_scope": (
                "contexts and contexts_attempted count response files or valid timing records. "
                "Missing artifacts do not establish that a context was not started."
            ),
            "cases_per_context": 1, "replicates_per_condition_case": 1,
            "model": "Inherited parent model: GPT-6 Astra Pro; immutable model revision is not exposed",
            "reasoning_settings": "Inherited without override in both conditions",
            "output_word_limit": 1200, "token_usage": None,
            "blinding": "Fresh contexts with instructions to read only one assigned packet; not an OS access-control boundary",
        },
        "limits": ["The selected cases form a small pilot, not a population accuracy estimate.",
                   "Input byte counts are not token counts or billing measurements.",
                   "Input byte counts describe prepared packets, including cases with no response.",
                   "Missing or invalid responses remain in the selected-case denominators.",
                   "Wall times are single observations and include tool latency.",
                   "Valid citations establish ID existence, not support for a causal claim.",
                   "Unknown on a control is abstention, not a confirmed healthy diagnosis."]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps({"aggregate": aggregate, "paired_rankings_equal": payload["paired_rankings_equal"]}, indent=2))


if __name__ == "__main__":
    main()
