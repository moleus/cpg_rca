"""Exploratory metric-only ranking with a fixed median-change formula.

Run writes predictions before the separate evaluate command can read answers.
It does not load logs, source-code graphs, or agent responses.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import gzip
import hashlib
import json
import math
from pathlib import Path
import resource
import subprocess
import time

import numpy as np
import pandas as pd

from eval.ranking.download_rcaeval import download
from eval.ranking.prepare_rcaeval import make_task_ids, sha256


def rank_metrics(frame: pd.DataFrame, candidates: list[str], half: int = 120):
    before_mask = (frame.time >= -half) & (frame.time < 0)
    after_mask = (frame.time >= 0) & (frame.time < half)
    rows = {"before": int(before_mask.sum()), "after": int(after_mask.sum())}
    evidence, by_service = [], defaultdict(list)
    for column in sorted(c for c in frame.columns if c != "time"):
        service = next((name for name in candidates if column.startswith(name + "_")), None)
        entry = {"metric": column, "service": service, "rows_before": rows["before"], "rows_after": rows["after"]}
        if service is None:
            entry["excluded"] = "outside_candidate_service_universe"
            evidence.append(entry)
            continue
        if not pd.api.types.is_numeric_dtype(frame[column]):
            entry["excluded"] = "non_numeric_metric"
            evidence.append(entry)
            continue
        before = frame.loc[before_mask, column].to_numpy(dtype=float, na_value=np.nan)
        after = frame.loc[after_mask, column].to_numpy(dtype=float, na_value=np.nan)
        before, after = before[np.isfinite(before)], after[np.isfinite(after)]
        entry.update({"finite_before": len(before), "finite_after": len(after)})
        if min(len(before), len(after)) < 2:
            entry["excluded"] = "fewer_than_two_finite_samples_in_a_half"
            evidence.append(entry)
            continue
        pre, post = float(np.median(before)), float(np.median(after))
        std = float(np.std(before, ddof=1))
        epsilon = 1e-6 * max(1.0, abs(pre))
        denominator = max(std, epsilon)
        delta = post - pre
        score = abs(delta) / denominator
        if not all(math.isfinite(x) for x in (pre, post, std, epsilon, delta, score)):
            raise ValueError(f"Non-finite derived metric statistic: {column}")
        entry.update({"median_before": pre, "median_after": post, "signed_change": delta,
                      "std_before_ddof1": std, "epsilon": epsilon, "denominator": denominator,
                      "epsilon_denominator": std <= epsilon, "score": score,
                      "signed_normalized_change": delta / denominator})
        evidence.append(entry)
        by_service[service].append(entry)
    services = []
    for name in sorted(candidates):
        available = by_service[name]
        winner = min(available, key=lambda x: (-x["score"], x["metric"])) if available else None
        services.append({"service": name, "score": winner["score"] if winner else None,
                         "eligible_metrics": len(available), "winning_metric": winner})
    supported = sorted((x for x in services if x["score"] is not None), key=lambda x: (-x["score"], x["service"]))
    return {"ranks": [x["service"] for x in supported], "max_score": supported[0]["score"] if supported else 0.0,
            "services": services, "rows": rows}, evidence


def run(manifest_path: Path, protocol_path: Path, data_root: Path, output: Path):
    started = time.perf_counter()
    verified = download(manifest_path, data_root, offline=True)
    manifest = json.loads(manifest_path.read_text())
    protocol = json.loads(protocol_path.read_text())
    if protocol["window_half_seconds"] != 120 or protocol["source_revision"] != manifest["revision"]:
        raise ValueError("Unsupported window or mismatched protocol/source revision")
    output.mkdir(parents=True, exist_ok=True)
    if any((output / name).exists() for name in ("predictions.json", "metric-evidence.jsonl.gz")):
        raise FileExistsError("Output predictions/evidence already exist")
    index = pd.read_parquet(data_root / "cases.parquet")
    rows = index.loc[index.dataset == manifest["cohort"], ["case", "inject_time", "time_start", "time_end"]].sort_values("case")
    expected = sorted(f["path"].split("/")[0] for f in manifest["files"] if f["path"].endswith("/metrics.parquet"))
    if list(rows.case) != expected or len(rows) != 90:
        raise ValueError("This exploratory protocol requires every one of the 90 RE2-OB cases")
    case_ids = make_task_ids(expected, "cpg-rca-ranking-v1:RE2-OB")
    ordered = sorted(expected, key=lambda x: hashlib.sha256(f"calibration-v1:RE2-OB:{x}".encode()).hexdigest())
    calibration_ids = {case: f"calibration_{i:04d}" for i, case in enumerate(ordered, 1)}
    predictions = {"evaluation": [], "calibration": []}
    audit = {"metric_columns": Counter(), "excluded_reasons": Counter(), "epsilon_denominator_metrics": 0,
             "evaluated_metrics": 0, "rows_per_window": []}
    raw_path = output / "metric-evidence.jsonl.gz"
    with raw_path.open("wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as zipped:
        for item in rows.to_dict(orient="records"):
            case = item["case"]
            frame = pd.read_parquet(data_root / case / "metrics.parquet")
            if frame.time.isna().any() or not pd.api.types.is_integer_dtype(frame.time):
                raise ValueError(f"Invalid metric time column: {case}")
            for kind, offset in (("fault", 0), ("healthy", -360), ("calibration", -600)):
                boundary = int(item["inject_time"]) + offset
                if item["time_start"] > boundary - 120 or item["time_end"] < boundary + 119:
                    raise ValueError(f"Declared recording does not cover window: {case}/{kind}")
                selected = frame.loc[(frame.time >= boundary - 120) & (frame.time < boundary + 120)].copy()
                selected["time"] = selected.time - boundary
                result, evidence = rank_metrics(selected, protocol["candidate_services"])
                task_id = calibration_ids[case] if kind == "calibration" else case_ids[case, kind]
                result["case_id"] = task_id
                predictions["calibration" if kind == "calibration" else "evaluation"].append(result)
                raw_record = {"case_id": task_id, "metrics": evidence, "rows": result["rows"]}
                zipped.write((json.dumps(raw_record, sort_keys=True, allow_nan=False) + "\n").encode())
                audit["metric_columns"][len(frame.columns) - 1] += 1
                audit["rows_per_window"].append({"case_id": task_id, **result["rows"]})
                for entry in evidence:
                    if "excluded" in entry:
                        audit["excluded_reasons"][entry["excluded"]] += 1
                    else:
                        audit["evaluated_metrics"] += 1
                        audit["epsilon_denominator_metrics"] += int(entry["epsilon_denominator"])
    for key in predictions:
        predictions[key].sort(key=lambda x: x["case_id"])
    result = {
        "schema_version": 1, "method": "median_change_max", "study_status": "post-hoc exploratory",
        "source_manifest_sha256": sha256(manifest_path), "protocol_sha256": sha256(protocol_path),
        "code_sha256": sha256(Path(__file__)), "verified_source": verified,
        "code_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "candidate_services": protocol["candidate_services"], "predictions": predictions,
        "audit": audit, "evidence_sha256": sha256(raw_path),
    }
    prediction_path = output / "predictions.json"
    prediction_path.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    performance = {"wall_seconds": time.perf_counter() - started,
                   "process_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                   "predictions_sha256": sha256(prediction_path), "evidence_sha256": sha256(raw_path),
                   "scope": "Offline source verification, 90 Parquet loads, 270 window rankings, evidence and prediction writes; no network or label scoring."}
    (output / "run.json").write_text(json.dumps(performance, indent=2) + "\n")
    return {**performance, "evaluation_windows": len(predictions["evaluation"]), "calibration_windows": len(predictions["calibration"])}


def prediction_failure(prediction):
    """An absent or failed run is unknown, never a zero anomaly score."""
    if prediction is None:
        return "missing"
    if not isinstance(prediction, dict):
        return "invalid_prediction"
    if prediction.get("status", "completed") not in ("completed", "success", "succeeded", "ok"):
        return "failed_status"
    if prediction.get("error"):
        return "reported_error"
    score = prediction.get("max_score")
    if isinstance(score, bool) or not isinstance(score, (int, float)):
        return "invalid_score"
    if not math.isfinite(score):
        return "nonfinite_score"
    ranks = prediction.get("ranks")
    if not isinstance(ranks, list) or any(not isinstance(name, str) for name in ranks) or len(set(ranks)) != len(ranks):
        return "invalid_ranks"
    services = prediction.get("services", [])
    if not isinstance(services, list):
        return "invalid_services"
    for service in services:
        if not isinstance(service, dict):
            return "invalid_service_record"
        service_score = service.get("score")
        # None is the original baseline's explicit unsupported-service value.
        if service_score is None:
            continue
        if isinstance(service_score, bool) or not isinstance(service_score, (int, float)):
            return "invalid_service_score"
        if not math.isfinite(service_score):
            return "nonfinite_service_score"
    return None


def rate_bounds(positives, unknown, total):
    return {"low": positives / total, "high": (positives + unknown) / total} if total else None


def evaluate(prediction_path: Path, answers_path: Path, output: Path):
    frozen_sha = sha256(prediction_path)
    payload = json.loads(prediction_path.read_text())
    answers = json.loads(answers_path.read_text())["answers"]
    by_id = {p["case_id"]: p for p in payload["predictions"]["evaluation"]}
    calibration = payload["predictions"]["calibration"]
    if len(calibration) > 90 or len(answers) != 180:
        raise ValueError("Unexpected evaluation/calibration cohort size")
    if len(by_id) != len(payload["predictions"]["evaluation"]):
        raise ValueError("Repeated evaluation case identifier")
    if len({p["case_id"] for p in calibration}) != len(calibration):
        raise ValueError("Repeated calibration case identifier")
    calibration_failures = [prediction_failure(p) for p in calibration]
    calibration_valid = [p for p, failure in zip(calibration, calibration_failures) if failure is None]
    calibration_missing = 90 - len(calibration)
    calibration_failed = sum(failure is not None for failure in calibration_failures)
    calibration_unknown = calibration_missing + calibration_failed
    # A missing maximum could exceed every observed value. Partial calibration
    # therefore cannot establish the fixed max-calibration threshold.
    threshold = max(p["max_score"] for p in calibration_valid) if not calibration_unknown else None
    scored = []
    for a in answers:
        pred = by_id.get(a["case_id"])
        failure = prediction_failure(pred)
        ranks = pred["ranks"] if failure is None else []
        truth = a["root_cause_service"]
        rank = ranks.index(truth) + 1 if truth in ranks else None
        scored.append({"case_id": a["case_id"], "is_fault": a["is_fault"],
                       "root_cause_service": truth, "group": a["group"], "repetition": a["repetition"],
                       "rank": rank, "top1": rank == 1, "top3": rank is not None and rank <= 3,
                       "reciprocal_rank": 1.0 / rank if rank else 0.0,
                       "alert": pred["max_score"] > threshold if failure is None and threshold is not None else None,
                       "prediction_present": pred is not None, "prediction_valid": failure is None,
                       "prediction_failure": failure,
                       "alarm_unknown_reason": failure or ("incomplete_calibration" if threshold is None else None)})
    faults = [x for x in scored if x["is_fault"]]
    controls = [x for x in scored if not x["is_fault"]]
    fault_alerts = sum(x["alert"] is True for x in faults)
    control_alerts = sum(x["alert"] is True for x in controls)
    fault_unknown = sum(x["alert"] is None for x in faults)
    control_unknown = sum(x["alert"] is None for x in controls)
    failed = sum(x["prediction_present"] and not x["prediction_valid"] for x in scored)

    def summary(items):
        return {"n": len(items), "top1_count": sum(x["top1"] for x in items),
                "top1": sum(x["top1"] for x in items) / len(items),
                "top3_count": sum(x["top3"] for x in items),
                "top3": sum(x["top3"] for x in items) / len(items),
                "mrr": sum(x["reciprocal_rank"] for x in items) / len(items)}

    report = {"method": payload["method"], "study_status": "post-hoc exploratory",
              "predictions_sha256_before_label_scoring": frozen_sha, "answers_sha256": sha256(answers_path),
              "fault_windows": summary(faults), "missing_predictions": sum(not x["prediction_present"] for x in scored),
              "failed_predictions": failed,
              "nonfinite_predictions": sum((x["prediction_failure"] or "").startswith("nonfinite") for x in scored),
              "prediction_failure_counts": dict(Counter(x["prediction_failure"] for x in scored if x["prediction_failure"])),
              "unknown_alarm_predictions": fault_unknown + control_unknown,
              "alarm": {"rule": "max_score strictly greater than max of 90 separate calibration scores",
                        "threshold": threshold, "fault_alerts": fault_alerts,
                        "fault_total": len(faults), "control_alerts": control_alerts,
                        "control_total": len(controls),
                        "fault_completed_cases": len(faults) - fault_unknown,
                        "fault_unknown_cases": fault_unknown,
                        "control_completed_cases": len(controls) - control_unknown,
                        "control_unknown_cases": control_unknown,
                        "alarm_recall": fault_alerts / len(faults) if faults and not fault_unknown else None,
                        "alarm_recall_bounds": rate_bounds(fault_alerts, fault_unknown, len(faults)),
                        "control_false_alarm_rate": control_alerts / len(controls) if controls and not control_unknown else None,
                        "control_false_alarm_rate_completed": control_alerts / (len(controls) - control_unknown) if len(controls) > control_unknown else None,
                        "control_false_alarm_rate_bounds": rate_bounds(control_alerts, control_unknown, len(controls)),
                        "calibration_expected_cases": 90,
                        "calibration_completed_cases": len(calibration_valid),
                        "calibration_missing_predictions": calibration_missing,
                        "calibration_failed_predictions": calibration_failed,
                        "calibration_nonfinite_predictions": sum((failure or "").startswith("nonfinite") for failure in calibration_failures)},
              "by_service": {name: summary([x for x in faults if x["root_cause_service"] == name]) for name in sorted({x["root_cause_service"] for x in faults})},
              "by_family": {name: summary([x for x in faults if x["group"] == name]) for name in sorted({x["group"] for x in faults})},
              "cases": scored,
              "limits": ["Exploratory result after the prior log comparison; not a new held-out confirmatory study.",
                         "No formula or threshold tuning against these labels was performed.",
                         "Thirty service/fault families have three repetitions each; records are not asserted independent.",
                         "Metric change localizes an observed symptom; it does not prove a causal mechanism or a code line.",
                         "Near-zero baseline variance and max aggregation can create large scores from small changes."]}
    if sha256(prediction_path) != frozen_sha:
        raise ValueError("Predictions changed during label scoring")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n")
    return {"fault_windows": report["fault_windows"], "alarm": report["alarm"],
            "missing_predictions": report["missing_predictions"], "failed_predictions": failed,
            "unknown_alarm_predictions": report["unknown_alarm_predictions"]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run_parser = commands.add_parser("run")
    for flag in ("manifest", "protocol", "data-root", "output"):
        run_parser.add_argument("--" + flag, type=Path, required=True)
    eval_parser = commands.add_parser("evaluate")
    for flag in ("predictions", "answers", "output"):
        eval_parser.add_argument("--" + flag, type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "run":
        result = run(args.manifest, args.protocol, args.data_root, args.output)
    else:
        result = evaluate(args.predictions, args.answers, args.output)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
