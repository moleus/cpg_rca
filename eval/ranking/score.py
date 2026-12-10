"""Evaluate saved predictions. Ground truth is read only in this stage."""
from __future__ import annotations

from collections import defaultdict
import argparse
import hashlib
import json
import math
from pathlib import Path
import random
from statistics import mean


def ranking_metrics(ranking, truth):
    """One root service; retain the effect of equal scores explicitly."""
    names = [entry["service"] for entry in ranking]
    if len(names) != len(set(names)):
        raise ValueError("Duplicate service in a ranking")
    scores = [float(entry["score"]) for entry in ranking]
    if any(not math.isfinite(score) for score in scores):
        raise ValueError("Non-finite score")
    if scores != sorted(scores, reverse=True):
        raise ValueError("Ranking is not ordered by score")
    if truth not in names:
        return {key: 0.0 for key in ("ac1", "ac3", "mrr", "ac1_ties", "ac3_ties", "mrr_ties")}
    index = names.index(truth)
    score = scores[index]
    tied = [i + 1 for i, x in enumerate(scores) if math.isclose(score, x, abs_tol=1e-12, rel_tol=0)]
    return {
        "ac1": float(index == 0), "ac3": float(index < 3), "mrr": 1 / (index + 1),
        "ac1_ties": sum(rank <= 1 for rank in tied) / len(tied),
        "ac3_ties": sum(rank <= 3 for rank in tied) / len(tied),
        "mrr_ties": mean(1 / rank for rank in tied),
    }


def cluster_interval(values, groups, *, seed=20261210, samples=4000):
    """Percentile interval from a fixed-seed bootstrap of whole fault families."""
    grouped = defaultdict(list)
    for value, group in zip(values, groups, strict=True):
        grouped[group].append(value)
    if not grouped:
        return None
    keys, rng = sorted(grouped), random.Random(seed)
    boot = []
    for _ in range(samples):
        draw = [x for key in rng.choices(keys, k=len(keys)) for x in grouped[key]]
        boot.append(mean(draw))
    boot.sort()
    return {"low": boot[int(.025 * (samples - 1))], "high": boot[int(.975 * (samples - 1))],
            "level": .95, "clusters": len(keys), "bootstrap_samples": samples}


def evaluate(predictions, labels, methods):
    if set(predictions) - set(labels):
        raise ValueError("Prediction IDs without labels")
    per_case = {}
    for case_id, label in labels.items():
        per_case[case_id] = {}
        case = predictions.get(case_id, {})
        for method in methods:
            result = case.get("methods", {}).get(method)
            entry = {"available": result is not None, "alarm": False, "no_signal": True}
            if result:
                entry.update({"alarm": result["calibration"]["alarm"],
                              "no_signal": result["status"] == "no_signal"})
            if label["is_fault"]:
                entry.update(ranking_metrics(result["ranking"] if result else [], label["root_cause_service"]))
            per_case[case_id][method] = entry
    fault_ids = [case_id for case_id, label in labels.items() if label["is_fault"]]
    control_ids = [case_id for case_id, label in labels.items() if not label["is_fault"]]
    aggregate = {}
    for method in methods:
        faults = [per_case[c][method] for c in fault_ids]
        controls = [per_case[c][method] for c in control_ids]
        alarm_faults = [x for x in faults if x["alarm"]]
        report = {
            "fault_cases": len(faults), "control_cases": len(controls),
            "missing_predictions": sum(not x[method]["available"] for x in per_case.values()),
            "fault_no_signal": sum(x["no_signal"] for x in faults),
            "alarm_recall": mean(x["alarm"] for x in faults) if faults else None,
            "control_false_alarm_rate": mean(x["alarm"] for x in controls) if controls else None,
            "alarm_and_correct_at_1": mean(x["alarm"] * x["ac1_ties"] for x in faults) if faults else None,
            "conditional_ac1_ties": mean(x["ac1_ties"] for x in alarm_faults) if alarm_faults else None,
        }
        for metric in ("ac1", "ac3", "mrr", "ac1_ties", "ac3_ties", "mrr_ties"):
            report[metric] = mean(x[metric] for x in faults) if faults else None
        groups = [labels[c]["family"] for c in fault_ids]
        report["ac1_ties_interval"] = cluster_interval([x["ac1_ties"] for x in faults], groups)
        by_family, by_service = {}, {}
        for key in sorted(set(groups)):
            members = [per_case[c][method] for c in fault_ids if labels[c]["family"] == key]
            by_family[key] = {"n": len(members), "ac1_ties": mean(x["ac1_ties"] for x in members)}
        for key in sorted({labels[c]["root_cause_service"] for c in fault_ids}):
            members = [per_case[c][method] for c in fault_ids if labels[c]["root_cause_service"] == key]
            by_service[key] = {"n": len(members), "ac1_ties": mean(x["ac1_ties"] for x in members)}
        report["by_family"], report["by_service"] = by_family, by_service
        report["macro_service_ac1_ties"] = mean(x["ac1_ties"] for x in by_service.values()) if by_service else None
        aggregate[method] = report
    paired = {}
    if all(method in methods for method in ("text_change", "code_change")):
        deltas = [per_case[c]["code_change"]["ac1_ties"] - per_case[c]["text_change"]["ac1_ties"] for c in fault_ids]
        paired = {"contrast": "code_change minus text_change", "ac1_ties_difference": mean(deltas),
                  "interval": cluster_interval(deltas, [labels[c]["family"] for c in fault_ids]),
                  "improved_cases": sum(x > 0 for x in deltas), "worse_cases": sum(x < 0 for x in deltas)}
    return {"aggregate": aggregate, "paired_primary_contrast": paired, "per_case": per_case}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--answers", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    payload = json.loads(args.predictions.read_text())
    answer_list = json.loads(args.answers.read_text())["answers"]
    labels = {a["case_id"]: {**a, "family": a["group"]} for a in answer_list}
    if len(labels) != len(answer_list):
        raise ValueError("Duplicate label ID")
    methods = sorted({m for case in payload["predictions"].values() for m in case["methods"]})
    report = evaluate(payload["predictions"], labels, methods)
    report["provenance"] = {
        "predictions_sha256": hashlib.sha256(args.predictions.read_bytes()).hexdigest(),
        "answers_sha256": hashlib.sha256(args.answers.read_bytes()).hexdigest(),
        "scorer_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({method: {k: v for k, v in values.items() if k in
                     ("fault_cases", "control_cases", "ac1_ties", "ac3_ties", "mrr_ties", "alarm_recall", "control_false_alarm_rate")}
                      for method, values in report["aggregate"].items()}, indent=2))


if __name__ == "__main__":
    main()
