"""Re-evaluate RCAEval metric alarms at a diagnosis deadline, with matched columns."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
from importlib.util import module_from_spec, spec_from_file_location
import io
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from eval.alert_localization import HORIZON, alert_candidates, ranking_frame
from eval.metric_triage import REPO, distances, download, download_case, rank

REVISION = "8b6c06a7a15bcecdbf70b611a13b789c5925dc17"
REFERENCE = "3c3e25f3f50a511beb777117b63ead4acb8fdf5a"
DEADLINE = 300
METHODS = (
    "native_ks_top3",
    "common_ks_top3", "common_ks_max", "common_signed_max", "common_absolute_max",
)


def status(alarm, end, injection, trigger_budget):
    if alarm is None or alarm > end:
        return "untriggered"
    if alarm < injection:
        return "early"
    if alarm > injection + trigger_budget:
        return "late"
    if alarm + HORIZON > end:
        return "censored"
    return "timely"


def service_scores(metric_scores, pool):
    grouped = defaultdict(list)
    for metric, score in metric_scores.items():
        service, split, name = metric.partition("_")
        if service and split and name and np.isfinite(score):
            grouped[service].append(score)
    return {service: float(np.mean(sorted(scores, reverse=True)[:pool]))
            for service, scores in grouped.items()}


def metric_ks(before, after):
    scores = {}
    for column in before:
        result = distances(before[column].to_numpy(), after[column].to_numpy())
        if result is not None:
            scores[column] = result[0]
    return scores


def scores_at(frame, alarm, reference):
    windows = ranking_frame(frame, alarm)
    if windows is None:
        return {name: {} for name in METHODS}, 0, 0
    before, after, times = windows
    dense = pd.concat([before.ffill().bfill(), after.ffill().bfill()])
    dense["time"] = times
    signed = reference(dense, inject_time=alarm, dataset="rcaeval")["scores"]
    reflected = -dense
    reflected["time"] = times
    negative = reference(reflected, inject_time=alarm, dataset="rcaeval")["scores"]
    if signed.keys() != negative.keys():
        raise ValueError("Reference feature selection changed under sign reflection")
    absolute = {metric: max(value, negative[metric]) for metric, value in signed.items()}

    common = list(signed)
    native_ks = metric_ks(before, after)
    common_ks = metric_ks(dense.loc[before.index, common], dense.loc[after.index, common])
    return {
        "native_ks_top3": service_scores(native_ks, 3),
        "common_ks_top3": service_scores(common_ks, 3),
        "common_ks_max": service_scores(common_ks, 1),
        "common_signed_max": service_scores(signed, 1),
        "common_absolute_max": service_scores(absolute, 1),
    }, len(native_ks), len(common)


def evaluate(table, case, reference):
    frame = table.to_pandas().sort_values("time").reset_index(drop=True)
    frame = frame.replace([np.inf, -np.inf], np.nan)
    end = int(frame.time.max()) + 1
    alarms = alert_candidates(frame)
    injection = int(case["inject_time"])
    label = case["root_cause_service"]
    scores = {}
    arms = {}
    for threshold, alarm in alarms.items():
        legacy = status(alarm, end, injection, DEADLINE)
        strict = status(alarm, end, injection, DEADLINE - HORIZON)
        if legacy == "timely" and alarm not in scores:
            scores[alarm] = scores_at(frame, alarm, reference)
        channels, native_cols, common_cols = scores.get(alarm, ({}, 0, 0))
        arms[f"{threshold:.2f}"] = {
            "alarm_delay_s": None if alarm is None else alarm - injection,
            "decision_delay_s": None if alarm is None else alarm + HORIZON - injection,
            "trigger_by_300_status": legacy,
            "decision_by_300_status": strict,
            "native_columns": native_cols,
            "common_columns": common_cols,
            "method_ranks": {name: rank(channels.get(name, {}), label) for name in METHODS},
            "method_candidates": {
                name: sum(value > 0 for value in channels.get(name, {}).values())
                for name in METHODS
            },
        }
    return {"case": case["case"], "fault": case["fault"], "label": label, "arms": arms}


def summarize(rows):
    summary = {}
    for arm in rows[0]["arms"]:
        summary[arm] = {}
        values = [row["arms"][arm] for row in rows]
        for rule in ("trigger_by_300_status", "decision_by_300_status"):
            timely = [row for row in values if row[rule] == "timely"]
            summary[arm][rule] = {
                "status": dict(Counter(row[rule] for row in values)),
                "positive_rank": {
                    name: sum(row["method_ranks"][name] is not None for row in timely)
                    for name in METHODS
                },
                "top1_top3": {
                    name: [sum(0 < (row["method_ranks"][name] or 99999) <= k
                               for row in timely) for k in (1, 3)]
                    for name in METHODS
                },
                "median_columns": {
                    name: float(np.median([row[name] for row in timely])) if timely else None
                    for name in ("native_columns", "common_columns")
                },
            }
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset")
    parser.add_argument("reference", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--cache", type=Path, required=True)
    args = parser.parse_args()
    root = args.reference.resolve()
    sys.path.insert(0, str(root))
    spec = spec_from_file_location("reference_baro", root / "RCAEval/e2e/baro.py")
    reference = module_from_spec(spec)
    spec.loader.exec_module(reference)

    base = f"{REPO}/resolve/{REVISION}"
    cases = [row for row in pq.read_table(io.BytesIO(download(f"{base}/cases.parquet"))).to_pylist()
             if row["dataset"] == args.dataset]
    expected = {"RE1": 125, "RE2": 90, "RE3": 30}[args.dataset[:3]]
    if len(cases) != expected or len({case["case"] for case in cases}) != expected:
        raise ValueError(f"{args.dataset}: expected {expected} unique cases")
    cache = args.cache / REVISION
    cache.mkdir(parents=True, exist_ok=True)
    rows = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        paths = pool.map(lambda case: download_case(case, base, cache), cases)
        for case, path in zip(cases, paths):
            row = evaluate(pq.read_table(path), case, reference.baro)
            row["sha256_metrics"] = hashlib.sha256(path.read_bytes()).hexdigest()
            rows.append(row)
    result = {"dataset": args.dataset, "cases": len(rows), "revision": REVISION,
              "reference": REFERENCE, "summary": summarize(rows)}
    args.out.write_text(json.dumps({**result, "rows": rows}, indent=2))
    print("RCA_DEADLINE_RESULT", json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
