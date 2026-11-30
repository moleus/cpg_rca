"""Small fixed panel of live-alert replays using the authors' original BARO package."""
import argparse
from collections import defaultdict
import hashlib
import io
import json
from pathlib import Path
import time
from unittest.mock import patch

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from sklearn.preprocessing import RobustScaler

from baro import _bocpd
from baro.anomaly_detection import bocpd
from baro.root_cause_analysis import preprocess, robust_scorer
from eval.alert_localization import alert_candidates, ranking_frame
from eval.metric_triage import REPO, distances, download, download_case

REV = "8b6c06a7a15bcecdbf70b611a13b789c5925dc17"
BARO = "e35f4ec1095e5cac891d52de9ad18a5b32a37ec8"
BIN, STEP, WINDOW, MAX_BINS = 15, 4, 48, 240


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def online(frame):
    anchor, end = int(frame.time.min()), int(frame.time.max()) + 1
    cols = sorted(c for c in frame if c != "time")
    preferred = [c for c in cols if ("latency" in c or "_error" in c)
                 and "queue-master" not in c and "rabbitmq_" not in c]
    # One series per service, then at most six services. Names only, no values.
    by_service = {}
    for c in sorted(preferred or cols, key=lambda x: digest("channel-v1:" + x)):
        by_service.setdefault(c.split("_", 1)[0], c)
    names = list(by_service.values())[:6]
    data = frame[names].groupby((frame.time-anchor)//BIN).median()
    last = min((end-anchor)//BIN, MAX_BINS)
    data = data.reindex(range(last))
    calls = []
    kernel = _bocpd.online_changepoint_detection
    posterior = {}

    def record(values, *args):
        R, maxes = kernel(values, *args)
        if not np.isfinite(R).all() or not np.allclose(R.sum(axis=0), 1):
            raise ValueError("Invalid run-length posterior")
        posterior.update(kernel_rows=len(values), kernel_channels=values.shape[1],
                         posterior_sha256=hashlib.sha256(R.tobytes()).hexdigest())
        return R, maxes

    prev_end = 10
    for stop in range(14, last+1, STEP):
        start = max(0, stop-WINDOW)
        window = data.iloc[start:stop]
        posterior.clear()
        with patch.object(_bocpd, "online_changepoint_detection", record):
            cps = [int(c) for c in bocpd(window)]
        # Find a change observable only since the previous decision. n is the
        # unfilled endpoint of upstream's maxes array and has no corresponding row.
        hits = [c for c in cps if prev_end <= start+c < stop]
        decision = anchor + BIN*stop
        calls.append(dict(start_bin=start, stop_bin=stop, available_at=decision,
                          returned_indices=cps, **posterior))
        if hits:
            return decision, names, calls
        prev_end = stop
    return None, names, calls


def localize(frame, when):
    windows = ranking_frame(frame, when)
    if windows is None:
        return {}, {}
    before, after, times = windows
    dense = pd.concat([before.ffill().bfill(), after.ffill().bfill()])
    dense["time"] = times
    result = robust_scorer(dense.copy(), anomalies=[len(before)])["ranks"]
    # Reconstruct the reference scores only to handle service-level ties. Check
    # every metric against the unmodified reference output before using scores.
    pre = preprocess(dense.iloc[:len(before)].copy())
    post = preprocess(dense.iloc[len(before):].copy())
    by_metric = {}
    for col in pre:
        if col in post:
            scale = RobustScaler().fit(pre[[col]].to_numpy())
            by_metric[col] = float(scale.transform(post[[col]].to_numpy()).max())
    assert sorted(by_metric, key=by_metric.get, reverse=True) == result
    signed, ks = {}, defaultdict(list)
    for col, score in by_metric.items():
        service, split, _ = col.partition("_")
        if split:
            signed[service] = max(score, signed.get(service, -np.inf))
    for col in before:
        service, split, _ = col.partition("_")
        if split:
            value = distances(before[col].to_numpy(), after[col].to_numpy())
            if value is not None:
                ks[service].append(value[0])
    return {"BARO": signed, "KS": {s:float(np.mean(sorted(v,reverse=True)[:3])) for s,v in ks.items()}}, {
        "before": len(before), "after": len(after), "reference_first_metrics": result[:3]}


def evaluate(path, truth):
    frame = pq.read_table(path).to_pandas().sort_values("time").reset_index(drop=True)
    frame = frame.loc[:, ~frame.columns.duplicated()].replace([np.inf,-np.inf], np.nan)
    start, end = int(frame.time.min()), int(frame.time.max())+1
    cutoff = start + BIN*MAX_BINS
    frame = frame[frame.time < cutoff]
    end = min(cutoff,end)
    first, names, calls = online(frame)
    fraction = alert_candidates(frame)[0.10]
    # An incomplete last bucket does not become an alarm.
    if fraction is not None and fraction > end:
        fraction = None
    anchors = {"original_bocpd":first, "fraction_10pct":fraction}
    results = {}
    for detector, alarm in anchors.items():
        scores, info = {}, {}
        if alarm is not None and alarm+120 <= end:
            scores, info = localize(frame, alarm)
        # Truth only enters after detecting and scoring.
        label, injection = truth["root_cause_service"], truth["inject_time"]
        delay = None if alarm is None else int(alarm-injection)
        status = ("untriggered" if alarm is None else "early" if delay < 0 else
                  "late" if delay > 300 else "censored" if alarm+120 > end else "timely")
        ranks = {k: (sum(a >= v[label] for a in v.values()) if label in v else None)
                 for k,v in scores.items()}
        results[detector] = dict(alarm=alarm, delay_s=delay, status=status,
                                 conservative_service_rank=ranks, **info)
    return dict(case=truth["case"], label=label, injection_time=int(injection),
                sha256=hashlib.sha256(path.read_bytes()).hexdigest(), start=start,
                end_exclusive=end, detector_columns=names, calls=calls, arms=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset")
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    base = f"{REPO}/resolve/{REV}"
    index = pq.read_table(io.BytesIO(download(f"{base}/cases.parquet"))).to_pylist()
    chosen = sorted((r for r in index if r["dataset"] == args.dataset),
                    key=lambda r: digest("baro-v1:"+r["case"]))[:2]
    assert len(chosen) == 2
    cache = Path("/tmp/baro-panel")
    cache.mkdir(exist_ok=True)
    rows = []
    for case in chosen:
        tick = time.monotonic()
        row = evaluate(download_case(case, base, cache), case)
        row["elapsed_s"] = round(time.monotonic()-tick, 2)
        print(row["case"], json.dumps(row["arms"]), flush=True)
        rows.append(row)
    report = dict(dataset=args.dataset, data_revision=REV, baro_revision=BARO, cases=rows)
    args.out.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print("BARO_RESULT", json.dumps({
        "dataset":args.dataset,
        "cases":[{"case":r["case"], "kernel_calls":sum("posterior_sha256" in c for c in r["calls"]),
                  "arms":r["arms"]} for r in rows]}), flush=True)


if __name__ == "__main__":
    main()
