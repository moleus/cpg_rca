"""Sequential alarm and reference BARO localization under a fixed evidence budget."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from importlib.util import module_from_spec, spec_from_file_location
import io
import json
from pathlib import Path
import sys
import warnings

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from eval.metric_triage import REPO, download, download_case, distances, rank

# Fixed before testing this detector. Relative to start of the observed record.
BIN = 15
HISTORY_BINS = 10
HORIZON = 120
MIN_OBSERVATIONS = 3
CROSSING_FRACTIONS = (0.10, 0.30)


def guarded_median(a):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        return np.nanmedian(a, axis=0)


def alert_candidates(frame):
    """First 2 consecutive 15s bins over threshold. Never reads the injection time."""
    anchor = int(frame["time"].min())
    bins = (frame["time"] - anchor) // BIN
    features = frame.drop(columns=["time"])
    aggregated = features.groupby(bins).median()
    # Reindex rather than treating two observations across a gap as consecutive.
    aggregated = aggregated.reindex(range(int(aggregated.index.max()) + 1)).to_numpy()
    training = aggregated[:HISTORY_BINS]
    center = guarded_median(training)
    mad = guarded_median(np.abs(training-center))
    stable = np.isfinite(training).sum(axis=0) >= 5
    scale = np.maximum(1.4826 * mad, np.maximum(.05*np.abs(center), 1e-12))
    alarms = dict.fromkeys(CROSSING_FRACTIONS)
    streak = Counter()
    for i, current in enumerate(aggregated[HISTORY_BINS:], HISTORY_BINS):
        live = stable & np.isfinite(current)
        if live.sum() < 3:
            streak.clear()
            continue
        fraction = (np.abs(current[live] - center[live]) > 4 * scale[live]).mean()
        for cutoff in CROSSING_FRACTIONS:
            streak[cutoff] = streak[cutoff]+1 if fraction >= cutoff else 0
            if alarms[cutoff] is None and streak[cutoff] == 2:
                # The last observed bin is available only at its right edge.
                alarms[cutoff] = anchor + (i+1)*BIN
    return alarms


def ranking_frame(frame, when):
    subset = frame.loc[(frame.time >= when-150) & (frame.time < when+HORIZON)]
    before = subset.loc[subset.time < when].drop(columns="time")
    after = subset.loc[subset.time >= when].drop(columns="time")
    if min(len(before), len(after)) < 3:
        return None
    cols = before.columns[(before.count() >= MIN_OBSERVATIONS) & (after.count() >= MIN_OBSERVATIONS)]
    if not len(cols):
        return None
    return before[cols], after[cols], subset["time"]


def localize(frame, when, ref):
    windows = ranking_frame(frame, when)
    if windows is None:
        return {}, {}, {}
    before, after, times = windows
    service_ks = {}
    for c in before.columns:
        if "_" not in c:
            continue
        d = distances(before[c].to_numpy(), after[c].to_numpy())
        if d is not None:
            service_ks.setdefault(c.split("_",1)[0], []).append(d[0])
    ks = {s:float(np.mean(sorted(v,reverse=True)[:3])) for s,v in service_ks.items()}
    # Reference BARO expects dense rows, and its own preprocessor drops constants
    # per segment. Fill only within each segment, after selecting observed columns.
    dense = pd.concat([before.ffill().bfill(), after.ffill().bfill()])
    dense["time"] = times
    def max_by_service(data):
        result = ref(data, inject_time=when, dataset="rcaeval")
        best = {}
        for metric, score in result["scores"].items():
            if "_" in metric and np.isfinite(score):
                service = metric.split("_",1)[0]
                best[service] = max(score, best.get(service, -np.inf))
        return best

    positive = max_by_service(dense)
    # RobustScaler centers on the median. Negating the same measurements
    # captures drops with the same IQR and per-segment column filtering.
    reflected = -dense
    reflected["time"] = times
    negative = max_by_service(reflected)
    absolute = {s:max(v, negative[s]) for s,v in positive.items()}
    return ks, positive, absolute


def measure(table, case, ref):
    frame = table.to_pandas().sort_values("time").reset_index(drop=True)
    truth = case["inject_time"]
    label = case["root_cause_service"]
    alarms = alert_candidates(frame)
    anchors = {"injection":truth, **{f"alarm_{k:.2f}":v for k,v in alarms.items()}}
    scores = {}
    arms = {}
    end = int(frame.time.max()) + 1
    for name, when in anchors.items():
        delay = None if when is None else int(when-truth)
        status = ("untriggered" if when is None else
                  "early" if when < truth else "late" if when > truth+300 else
                  "censored" if when+HORIZON > end else "timely")
        if when is not None and when+HORIZON <= end and when not in scores:
            scores[when] = localize(frame, when, ref)
        ks,robust,symmetric = scores.get(when, ({},{},{}))
        arms[name] = {"delay":delay, "status":status,
                      "absolute_rank":rank(symmetric,label), "ks_rank":rank(ks,label), "baro_rank":rank(robust,label),
                      "ks_candidates":len(ks), "baro_candidates":len(robust)}
    return {"case":case["case"], "fault":case["fault"], "label":label,
            "observation_lead_s":int(truth-frame.time.min()), "arms":arms}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset")
    parser.add_argument("revision")
    parser.add_argument("reference", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--cache",type=Path,required=True)
    args = parser.parse_args()
    root = args.reference.resolve()
    sys.path.insert(0,str(root))
    spec = spec_from_file_location("reference_baro",root/"RCAEval/e2e/baro.py")
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    base = f"{REPO}/resolve/{args.revision}"
    cases = [r for r in pq.read_table(io.BytesIO(download(f"{base}/cases.parquet"))).to_pylist()
             if r["dataset"] == args.dataset]
    expected = {"RE1":125,"RE2":90,"RE3":30}[args.dataset[:3]]
    if len(cases) != expected:
        raise ValueError(f"{len(cases)} cases, expected {expected}")
    args.cache = args.cache / args.revision
    args.cache.mkdir(parents=True,exist_ok=True)
    rows = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        for case,path in zip(cases,pool.map(lambda c:download_case(c,base,args.cache),cases)):
            rows.append(measure(pq.read_table(path),case,mod.baro))
    summary = {}
    for name in rows[0]["arms"]:
        arms = [r["arms"][name] for r in rows]
        timely = [r for r in arms if r["status"]=="timely"]
        summary[name] = {"status":dict(Counter(r["status"] for r in arms)),
                         "median_delay_timely":float(np.median([r["delay"] for r in timely])) if timely else None}
        for key in ("ks_rank","baro_rank","absolute_rank"):
            summary[name][key] = [sum(0 < (r[key] or 99999) <= k for r in timely) for k in (1,3)]
    result = {"dataset":args.dataset,"revision":args.revision,"cases":len(cases),
              "summary":summary,"rows":rows}
    args.out.write_text(json.dumps(result,indent=2))
    print("RCA_ALERT_RESULT",json.dumps({k:v for k,v in result.items() if k!="rows"}))


if __name__ == "__main__":
    main()
