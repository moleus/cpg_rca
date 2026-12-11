"""Convert the public Nezha dataset (FSE 2023) into label-free case windows plus a separate label file.

Layout of the source (rca_data/<day>/): one fault_list.json, per-minute log/trace files named
HH_MM_{log,trace}.csv, whole-day per-pod metric files at one-minute resolution.
Each fault owns three consecutive minute files starting at the minute of its injection time.
t0 is the injection time (the alarm time of the case). Data before t0 is the pre window, data after it the post window.

Output (store/<system>/):
  cases.json    [{cid, day, system, candidates, t0_epoch}]      read by rankers
  labels.json   {cid: {service, pod, fault, inner}}             read only by the scorer
  case/<cid>/{logs,traces,metrics}.parquet, keys.json
  normal/<day>/{logs,traces}.parquet                            fault-free minute of the same day
Times are seconds relative to t0.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from research.lab import signals

SYSTEMS = {"ob": ["2022-08-22", "2022-08-23"], "ts": ["2023-01-29", "2023-01-30"]}
LINE = re.compile(r"^\S+\s+(\w+)\s+(\S+)\s+TraceID:\s*(\S*)\s+SpanID:\s*(\S*)\s*(.*)$", re.S)
IDS = re.compile(r"TraceID:\s*\S*\s+SpanID:\s*\S*\s*")
POD = re.compile(r"^(.*)-[0-9a-f]{6,10}-[0-9a-z]{5}$")


def service_of(pod: str) -> str:
    match = POD.match(pod)
    return match.group(1) if match else pod


def parse_log_file(path: Path, system: str) -> pd.DataFrame:
    frame = pd.read_csv(path, usecols=["TimeUnixNano", "PodName", "TraceID", "SpanID", "Log"], dtype=str)
    rows = []
    for nano, pod, trace, span, raw in zip(frame.TimeUnixNano, frame.PodName, frame.TraceID, frame.SpanID, frame.Log):
        try:
            text = json.loads(raw)["log"]
        except Exception:
            continue
        severity, key, message = "info", None, text
        if system == "ob":
            try:
                inner = json.loads(text)
                message = str(inner.get("message", text))
                severity = str(inner.get("severity", "info"))
            except Exception:
                pass
            message = IDS.sub("", message).strip()
        else:
            match = LINE.match(text.strip())
            if match:
                severity, key, message = match.group(1), match.group(2), match.group(5).strip()
            else:
                message = IDS.sub("", text).strip()
        key = key or signals.template(message)
        err = bool(signals.ERROR_WORDS.search(message[:300])) or severity.lower() in {"error", "warn", "warning", "fatal", "severe"}
        rows.append((int(nano) / 1e9, service_of(pod), trace if isinstance(trace, str) else "", span if isinstance(span, str) else "",
                     key, err, message[:160]))
    return pd.DataFrame(rows, columns=["abs", "service", "trace", "span", "key", "err", "text"])


def parse_trace_file(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path, dtype={"TraceID": str, "SpanID": str, "ParentID": str})
    return pd.DataFrame({"trace": frame.TraceID, "span": frame.SpanID, "parent": frame.ParentID.fillna("root"),
                         "service": frame.PodName.map(service_of), "op": frame.OperationName,
                         "abs": frame.StartTimeUnixNano / 1e9, "dur": frame.Duration.astype(float)})


def parse_metrics(folder: Path) -> pd.DataFrame:
    """Wide table: abs, '<service>__<kind>' for every per-pod metric file (system-level files are skipped)."""
    parts = {}
    for path in sorted(folder.glob("*_metric.csv")):
        frame = pd.read_csv(path)
        pod = str(frame.PodName.iloc[0])
        service = service_of(pod)
        frame = frame.drop_duplicates("TimeStamp").set_index("TimeStamp")
        for column in frame.columns:
            if column in ("Time", "PodName") or column.startswith("Node"):
                continue
            parts[f"{service}__{column}"] = pd.to_numeric(frame[column], errors="coerce")
    table = pd.DataFrame(parts)
    table.index.name = "abs"
    return table.reset_index()


def case_files(day_dir: Path, minute: str) -> list[str]:
    hh, mm = int(minute[:2]), int(minute[3:5])
    stamps = []
    for i in range(3):
        total = hh * 60 + mm + i
        stamps.append(f"{total // 60 % 24:02d}_{total % 60:02d}")
    return stamps


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--nezha", required=True, help="checkout of the Nezha repository")
    ap.add_argument("--system", required=True, choices=list(SYSTEMS))
    ap.add_argument("--store", required=True)
    args = ap.parse_args(argv)
    root = Path(args.nezha)
    out = Path(args.store) / args.system
    (out / "case").mkdir(parents=True, exist_ok=True)
    inner_labels = json.loads((root / "construct_data" / f"root_cause_{'hipster' if args.system == 'ob' else 'ts'}.json").read_text())
    cases, labels = [], {}
    for day in SYSTEMS[args.system]:
        rca = root / "rca_data" / day
        faults = json.loads((rca / f"{day}-fault_list.json").read_text())
        metrics = parse_metrics(rca / "metric")
        normal = out / "normal" / day
        normal.mkdir(parents=True, exist_ok=True)
        log_n = next((root / "construct_data" / day / "log").glob("*_log.csv"))
        trace_n = next((root / "construct_data" / day / "trace").glob("*_trace.csv"))
        nl, nt = parse_log_file(log_n, args.system), parse_trace_file(trace_n)
        t_ref = float(nt["abs"].max())
        nl.assign(t=nl["abs"] - t_ref).drop(columns="abs").to_parquet(normal / "logs.parquet")
        nt.assign(t=nt["abs"] - t_ref).drop(columns="abs").to_parquet(normal / "traces.parquet")
        for hour, items in sorted(faults.items()):
            for fault in items:
                minute = fault["inject_time"][11:16]
                stamps = case_files(rca, minute)
                logs = [rca / "log" / f"{s}_log.csv" for s in stamps]
                traces = [rca / "trace" / f"{s}_trace.csv" for s in stamps]
                if not all(p.exists() for p in logs + traces):
                    print("skip (missing files)", day, minute, file=sys.stderr)
                    continue
                cid = f"{day}_{minute.replace(':', '')}"
                # Injection time as UTC clock (the file clock is UTC; the epoch field of the TS fault lists is shifted).
                t0 = pd.Timestamp(fault["inject_time"], tz="UTC").timestamp()
                lg = pd.concat([parse_log_file(p, args.system) for p in logs], ignore_index=True)
                tr = pd.concat([parse_trace_file(p) for p in traces], ignore_index=True)
                folder = out / "case" / cid
                folder.mkdir(parents=True, exist_ok=True)
                lg.assign(t=lg["abs"] - t0).drop(columns="abs").to_parquet(folder / "logs.parquet")
                tr.assign(t=tr["abs"] - t0).drop(columns="abs").to_parquet(folder / "traces.parquet")
                window = metrics.loc[(metrics["abs"] >= t0 - 900) & (metrics["abs"] <= t0 + 240)]
                window.assign(t=window["abs"] - t0).drop(columns="abs").to_parquet(folder / "metrics.parquet")
                service = service_of(fault["inject_pod"])
                cands = sorted({c.split("__")[0] for c in metrics.columns if "__" in c})
                cases.append({"cid": cid, "day": day, "system": args.system, "candidates": cands, "t0_epoch": t0,
                              "minute": minute})
                labels[cid] = {"service": service, "pod": fault["inject_pod"], "fault": fault["inject_type"],
                               "inner": inner_labels.get(service, {}).get(fault["inject_type"])}
    (out / "cases.json").write_text(json.dumps(cases, indent=1))
    (out / "labels.json").write_text(json.dumps(labels, indent=1))
    print(args.system, len(cases), "cases")


if __name__ == "__main__":
    main()
