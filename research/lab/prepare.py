"""Build a compact, label-separated window store for one RCAEval dataset.

Input: the public Hugging Face dataset phamquiluan/RCAEval at a pinned revision.
Output: store/<dataset>/<cid>/{logs,metrics,traces}.parquet with time relative to
the injection, store/<dataset>/index.json (no labels) and truth.json (labels).
Experiment code reads index.json only; the scorer reads truth.json.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import time
import urllib.request

import pandas as pd

REVISION = "8b6c06a7a15bcecdbf70b611a13b789c5925dc17"
BASE = f"https://huggingface.co/datasets/phamquiluan/RCAEval/resolve/{REVISION}/"
RANGE = (-720.0, 420.0)
STORE_VERSION = 1


def cid_of(case: str) -> str:
    return "c" + hashlib.sha256(f"lab-v1:{case}".encode()).hexdigest()[:12]


def fetch(relative: str, cache: Path, offline: bool = False) -> Path:
    target = cache / relative
    if target.exists() and target.stat().st_size > 0:
        return target
    if offline:
        raise FileNotFoundError(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    last = None
    for attempt in range(6):
        try:
            request = urllib.request.Request(BASE + relative, headers={"User-Agent": "rca-lab/1"})
            with urllib.request.urlopen(request, timeout=180) as stream:
                payload = stream.read()
            temporary = target.with_name(target.name + ".part")
            temporary.write_bytes(payload)
            temporary.replace(target)
            return target
        except Exception as error:  # network errors are retried with backoff
            last = error
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"Download failed: {relative}: {last}")


def to_seconds(values: pd.Series) -> pd.Series:
    """Convert integer epoch values in s, ms, us or ns to float seconds."""
    numeric = pd.to_numeric(values, errors="coerce").astype("float64")
    scale = float(numeric.dropna().abs().median()) if numeric.notna().any() else 0.0
    if scale > 1e17:
        return numeric / 1e9
    if scale > 1e14:
        return numeric / 1e6
    if scale > 1e11:
        return numeric / 1e3
    return numeric


def split_metric(column: str) -> tuple[str, str]:
    service, _, kind = column.rpartition("_")
    return service, kind


def reduce_case(row: dict, cache: Path, output: Path, offline: bool) -> dict:
    case, inject = row["case"], float(row["inject_time"])
    folder = output / cid_of(case)
    folder.mkdir(parents=True, exist_ok=True)
    lo, hi = RANGE
    info = {"cid": cid_of(case), "files": {}, "rows": {}}
    metrics = pd.read_parquet(fetch(f"{case}/metrics.parquet", cache, offline))
    metrics["t"] = to_seconds(metrics["time"]) - inject
    metrics = metrics.drop(columns=["time"])
    metrics = metrics.loc[(metrics.t >= lo) & (metrics.t < hi)].sort_values("t").reset_index(drop=True)
    metrics.to_parquet(folder / "metrics.parquet", index=False, compression="zstd")
    info["rows"]["metrics"] = len(metrics)
    info["metric_columns"] = [c for c in metrics.columns if c != "t"]
    if row["has_logs"]:
        logs = pd.read_parquet(fetch(f"{case}/logs.parquet", cache, offline))
        frame = pd.DataFrame({"t": to_seconds(logs["timestamp"]) - inject,
                              "service": logs["container_name"].astype(str),
                              "message": logs["message"].astype(str)})
        frame = frame.loc[(frame.t >= lo) & (frame.t < hi)].sort_values("t", kind="stable").reset_index(drop=True)
        frame.to_parquet(folder / "logs.parquet", index=False, compression="zstd")
        info["rows"]["logs"] = len(frame)
    if row["has_traces"]:
        traces = pd.read_parquet(fetch(f"{case}/traces.parquet", cache, offline))
        frame = pd.DataFrame({
            "t": pd.to_numeric(traces["startTime"], errors="coerce").astype("float64") / 1e6 - inject,
            "traceID": traces["traceID"].astype(str),
            "spanID": traces["spanID"].astype(str),
            "parentSpanID": traces["parentSpanID"].astype("string").fillna("").astype(str),
            "service": traces["serviceName"].astype(str),
            "op": traces["operationName"].astype("string").fillna("").astype(str),
            "method": traces["methodName"].astype("string").fillna("").astype(str),
            "duration": pd.to_numeric(traces["duration"], errors="coerce").astype("float64"),
            "status": pd.to_numeric(traces["statusCode"], errors="coerce").astype("float64"),
        })
        frame = frame.loc[(frame.t >= lo) & (frame.t < hi)].sort_values("t", kind="stable").reset_index(drop=True)
        frame.to_parquet(folder / "traces.parquet", index=False, compression="zstd")
        info["rows"]["traces"] = len(frame)
    return info


def prepare(dataset: str, cache: Path, store: Path, offline: bool = False, only: list[str] | None = None,
            workers: int = 6) -> dict:
    index = pd.read_parquet(fetch("cases.parquet", cache, offline))
    rows = index.loc[index.dataset == dataset].sort_values("case").to_dict(orient="records")
    if only:
        rows = [row for row in rows if row["case"] in only]
    if not rows:
        raise ValueError(f"No cases for {dataset}")
    output = store / dataset
    output.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        infos = list(pool.map(lambda row: reduce_case(row, cache, output, offline), rows))
    candidates = sorted({split_metric(column)[0] for info in infos for column in info["metric_columns"]})
    truth = {}
    for row in rows:
        if row["root_cause_service"] not in candidates:
            raise ValueError(f"Root cause outside candidate universe: {row['case']}")
        truth[cid_of(row["case"])] = {"case": row["case"], "service": row["root_cause_service"],
                                      "fault": row["fault"], "repetition": int(row["repetition"])}
    public = {"store_version": STORE_VERSION, "dataset": dataset, "system": rows[0]["system"],
              "revision": REVISION, "range": list(RANGE), "candidates": candidates,
              "has_logs": bool(all(row["has_logs"] for row in rows)),
              "has_traces": bool(all(row["has_traces"] for row in rows)),
              "cases": sorted(info["cid"] for info in infos),
              "rows": {info["cid"]: info["rows"] for info in infos}}
    (output / "index.json").write_text(json.dumps(public, indent=1) + "\n")
    (output / "truth.json").write_text(json.dumps(truth, indent=1, sort_keys=True) + "\n")
    return {"dataset": dataset, "cases": len(rows), "candidates": len(candidates)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--store", type=Path, required=True)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--only", nargs="*")
    args = parser.parse_args(argv)
    print(json.dumps(prepare(args.dataset, args.cache, args.store, args.offline, args.only)))


if __name__ == "__main__":
    main()
