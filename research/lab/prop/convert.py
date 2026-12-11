"""Reduce one case of the public propagation benchmark to a compact feature store.

Input: a case folder with normal_*.parquet and abnormal_*.parquet (traces, logs, metrics,
metrics_sum, metrics_histogram) plus env.json (window boundaries) and injection.json (label).
Output (folder store/<case>/):
    spans_bin.parquet     per (service, kind, 10 s bin): n, err, sum log1p duration, sum log1p self time
    spans_op.parquet      per (window, service, kind, op): n, err, sums and squares of log1p duration / self time
    spans_svc.parquet     per (window, service, kind): n, p50, p95 duration (us)
    edges.parquet         per (window, caller, callee): n, client/server log duration sums, errors
    traces.parquet        per trace: window, entry op, duration, error flag, service masks
    logs_bin.parquet      per (service, template, level class, 20 s bin): count
    metrics_bin.parquet   per (service, metric, 20 s bin): value (counters become rates)
    meta.json             time origin, candidates, service index for the masks
Labels go to a separate file (labels.json) written by the driver; ranking code never reads it.
Time is seconds relative to the start of the abnormal window; the normal window is negative.
"""
from __future__ import annotations

import json
from pathlib import Path
import re

import numpy as np
import pandas as pd

WINDOW = 240.0
SPAN_BIN, LOG_BIN, METRIC_BIN = 10, 20, 20
KINDS = {"Internal": 0, "Client": 1, "Server": 2}
ENTRY = {"loadgenerator"}
COUNTER = r"(?:\.time|_total|\.io|\.errors|\.exported|\.seen|^processed\w+|class\.loaded|class\.unloaded|page_faults)$"
_MASKS = [
    (re.compile(r"^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}[.,]?\d*\s*"), ""),
    (re.compile(r"\[[^\]]{0,40}exec-\d+\]|\[[a-z0-9-]*-\d+\]"), "[T]"),
    (re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"), "<*>"),
    (re.compile(r"\b[0-9a-fA-F]{12,}\b"), "<*>"),
    (re.compile(r"'[^']*'|\"[^\"]*\""), "<*>"),
    (re.compile(r"\[[^\]]*\]"), "<*>"),
    (re.compile(r"\b[A-Z0-9]{8,}\b"), "<*>"),
    (re.compile(r"\d+(?:[.,:]\d+)*"), "<*>"),
]


def template(message) -> str:
    """Source-free template: mask variable tokens and keep the first 12 words (older cases have no stored templates)."""
    text = (message or "")[:400]
    for pattern, replacement in _MASKS:
        text = pattern.sub(replacement, text)
    return " ".join(text.split()[:12])


ERR_LEVELS = {"ERROR": 2, "SEVERE": 2, "FATAL": 2, "CRITICAL": 2, "WARN": 1, "WARNING": 1}


def _seconds(series: pd.Series, t0: pd.Timestamp) -> np.ndarray:
    return ((series - t0).dt.total_seconds()).to_numpy()


def spans_tables(folder: Path, t0: pd.Timestamp):
    frames = []
    for window, name in ((0, "normal"), (1, "abnormal")):
        frame = pd.read_parquet(folder / f"{name}_traces.parquet", columns=[
            "time", "trace_id", "span_id", "parent_span_id", "span_name", "attr.span_kind", "service_name",
            "duration", "attr.status_code", "attr.http.response.status_code"])
        frame["window"] = window
        frames.append(frame)
    spans = pd.concat(frames, ignore_index=True)
    spans["t"] = _seconds(spans.time, t0)
    spans["dur"] = spans.duration.astype("float64") / 1e3  # microseconds
    http = spans["attr.http.response.status_code"].fillna(0)
    spans["err"] = ((spans["attr.status_code"] == "Error") | (http >= 400)).astype("int8")
    spans["kind"] = spans["attr.span_kind"].map(KINDS).fillna(0).astype("int8")
    spans["op"] = spans.span_name.astype(str).str.slice(0, 120)
    spans = spans.rename(columns={"service_name": "svc", "trace_id": "tid", "span_id": "sid", "parent_span_id": "pid"})
    spans = spans[["window", "t", "tid", "sid", "pid", "svc", "op", "kind", "dur", "err"]]
    # self time: duration minus the summed durations of direct children
    child_sum = spans.loc[spans.pid != ""].groupby(["tid", "pid"]).dur.sum().rename("child").reset_index()
    spans = spans.merge(child_sum, left_on=["tid", "sid"], right_on=["tid", "pid"], how="left", suffixes=("", "_c"))
    spans["child"] = spans.child.fillna(0.0)
    spans["self"] = (spans.dur - spans.child).clip(lower=0.0)
    spans["ld"] = np.log1p(spans.dur)
    spans["ls"] = np.log1p(spans["self"])
    return spans.drop(columns=[c for c in spans.columns if c.endswith("_c")])


def reduce_spans(spans: pd.DataFrame, out: Path, services: list[str]):
    spans = spans.assign(bin=np.floor(spans.t / SPAN_BIN).astype("int16"))
    grouped = spans.groupby(["svc", "kind", "bin"]).agg(n=("err", "size"), err=("err", "sum"), ld=("ld", "sum"),
                                                        ls=("ls", "sum")).reset_index()
    grouped.to_parquet(out / "spans_bin.parquet", index=False)
    op = spans.assign(ld2=spans.ld ** 2, ls2=spans.ls ** 2).groupby(["window", "svc", "kind", "op"]).agg(
        n=("err", "size"), err=("err", "sum"), ld=("ld", "sum"), ld2=("ld2", "sum"),
        ls=("ls", "sum"), ls2=("ls2", "sum")).reset_index()
    op.to_parquet(out / "spans_op.parquet", index=False)
    quant = spans.groupby(["window", "svc", "kind"]).dur.agg(
        n="size", p50=lambda s: s.quantile(0.5), p95=lambda s: s.quantile(0.95)).reset_index()
    quant.to_parquet(out / "spans_svc.parquet", index=False)
    # cross-service edges: a child span whose parent span belongs to another service
    parents = spans[["tid", "sid", "svc", "dur", "err"]].rename(
        columns={"sid": "pid", "svc": "caller", "dur": "pdur", "err": "perr"})
    joined = spans.loc[spans.pid != ""].merge(parents, on=["tid", "pid"], how="inner")
    cross = joined.loc[joined.caller != joined.svc].assign(
        lp=lambda d: np.log1p(d.pdur), lc=lambda d: np.log1p(d.dur))
    edges = cross.groupby(["window", "caller", "svc"]).agg(
        n=("err", "size"), perr=("perr", "sum"), cerr=("err", "sum"), lp=("lp", "sum"), lc=("lc", "sum"),
        lp2=("lp", lambda s: float((s ** 2).sum())), lc2=("lc", lambda s: float((s ** 2).sum()))).reset_index()
    edges = edges.rename(columns={"svc": "callee"})
    edges.to_parquet(out / "edges.parquet", index=False)
    # per trace
    index = {name: i for i, name in enumerate(services)}
    spans = spans.assign(bit=spans.svc.map(index))
    spans = spans.loc[spans.bit.notna()]
    spans["bit"] = spans.bit.astype("int64")
    spans["mask"] = np.left_shift(np.int64(1), spans.bit.to_numpy())
    spans["emask"] = np.where(spans.err.to_numpy() > 0, spans["mask"].to_numpy(), 0)
    spans["entry"] = spans.pid == ""
    traces = spans.groupby("tid").agg(
        window=("window", "first"), t=("t", "min"), mask=("mask", lambda s: int(np.bitwise_or.reduce(s.to_numpy()))),
        emask=("emask", lambda s: int(np.bitwise_or.reduce(s.to_numpy()))), dur=("dur", "max"), err=("err", "max"),
        n=("err", "size"))
    roots = spans.loc[spans.entry].drop_duplicates("tid").set_index("tid")
    traces["entry_op"] = roots.op.reindex(traces.index).fillna("")
    traces["entry_dur"] = roots.dur.reindex(traces.index).fillna(traces.dur)
    traces["entry_err"] = roots.err.reindex(traces.index).fillna(0).astype("int8")
    traces["entry_svc"] = roots.svc.reindex(traces.index).fillna("")
    traces.reset_index(drop=True).to_parquet(out / "traces.parquet", index=False)


def reduce_logs(folder: Path, t0: pd.Timestamp, out: Path):
    frames = []
    for window, name in ((0, "normal"), (1, "abnormal")):
        frame = pd.read_parquet(folder / f"{name}_logs.parquet", columns=["time", "service_name", "level", "message"])
        frames.append(frame)
    logs = pd.concat(frames, ignore_index=True)
    logs["bin"] = np.floor(_seconds(logs.time, t0) / LOG_BIN).astype("int16")
    logs["lvl"] = logs.level.str.upper().map(ERR_LEVELS).fillna(0).astype("int8")
    unique = pd.Series(logs.message.unique())
    logs["tpl"] = logs.message.map(dict(zip(unique, unique.map(template)))).fillna("").str.slice(0, 200)
    table = logs.groupby(["service_name", "tpl", "lvl", "bin"]).size().rename("n").reset_index()
    table.rename(columns={"service_name": "svc"}).to_parquet(out / "logs_bin.parquet", index=False)


def reduce_metrics(folder: Path, t0: pd.Timestamp, out: Path):
    pieces = []
    for kind in ("metrics", "metrics_sum"):
        frames = [pd.read_parquet(folder / f"{name}_{kind}.parquet") for name in ("normal", "abnormal")]
        frame = pd.concat(frames, ignore_index=True)
        frame["t"] = _seconds(frame.time, t0)
        attrs = [c for c in frame.columns if c.startswith("attr.") and c not in ("attr.k8s.node.name",)]
        frame["series"] = frame[attrs].astype(str).agg("|".join, axis=1) if len(frame) else ""
        counter = frame.metric.str.contains(COUNTER)
        level = frame.loc[~counter, ["service_name", "metric", "t", "value"]]
        rate = frame.loc[counter].sort_values("t")
        if len(rate):
            keys = ["service_name", "metric", "series"]
            prev_v, prev_t = rate.groupby(keys).value.shift(1), rate.groupby(keys).t.shift(1)
            delta = (rate.value - prev_v) / (rate.t - prev_t).replace(0, np.nan)
            delta = delta.where(delta >= 0)
            rate = rate.assign(value=delta).dropna(subset=["value"])[["service_name", "metric", "t", "value"]]
            rate["metric"] = rate.metric + ":rate"
        pieces += [level, rate]
    hist = [pd.read_parquet(folder / f"{name}_metrics_histogram.parquet", columns=["time", "metric", "service_name", "count", "sum"])
            for name in ("normal", "abnormal")]
    hist = pd.concat(hist, ignore_index=True)
    hist["t"] = _seconds(hist.time, t0)
    hist["value"] = hist["sum"] / hist["count"].replace(0, np.nan)
    hist["metric"] = hist.metric + ":mean"
    pieces.append(hist[["service_name", "metric", "t", "value"]].dropna())
    allm = pd.concat(pieces, ignore_index=True)
    allm["bin"] = np.floor(allm.t / METRIC_BIN).astype("int16")
    table = allm.groupby(["service_name", "metric", "bin"]).value.mean().astype("float32").reset_index()
    table.rename(columns={"service_name": "svc"}).to_parquet(out / "metrics_bin.parquet", index=False)


def label_of(folder: Path) -> dict:
    inj = json.loads((folder / "injection.json").read_text())
    truth = inj.get("ground_truth") or {}
    return {"service": truth.get("service") or [], "pod": truth.get("pod"), "container": truth.get("container"),
            "function": truth.get("function"), "metric": truth.get("metric"), "span": truth.get("span"),
            "fault_type": inj.get("fault_type"), "display_config": inj.get("display_config"),
            "pre_duration": inj.get("pre_duration"), "duration": json.loads(inj["display_config"]).get("duration")
            if isinstance(inj.get("display_config"), str) else None}


def convert_case(folder: Path, store: Path) -> dict:
    """Write store/<case>/ and return the label record (to be written to a separate file)."""
    env = json.loads((folder / "env.json").read_text())
    t0 = pd.Timestamp(int(env["ABNORMAL_START"]), unit="s", tz="UTC")
    out = store / folder.name
    out.mkdir(parents=True, exist_ok=True)
    spans = spans_tables(folder, t0)
    # candidates: every service that appears in the normal window of any modality
    normal_services = set(spans.loc[spans.window == 0, "svc"])
    for name, col in (("normal_logs", "service_name"), ("normal_metrics", "service_name")):
        normal_services |= set(pd.read_parquet(folder / f"{name}.parquet", columns=[col])[col].dropna().unique())
    candidates = sorted(s for s in normal_services if s and s not in ENTRY)
    services = sorted(set(spans.svc))
    reduce_spans(spans, out, services)
    reduce_logs(folder, t0, out)
    reduce_metrics(folder, t0, out)
    (out / "meta.json").write_text(json.dumps({"case": folder.name, "t0": t0.isoformat(), "candidates": candidates,
                                                "mask_services": services, "entry": sorted(ENTRY),
                                                "windows": [env["NORMAL_START"], env["NORMAL_END"],
                                                            env["ABNORMAL_START"], env["ABNORMAL_END"]]}))
    return label_of(folder)


if __name__ == "__main__":
    import sys
    folder, store = Path(sys.argv[1]), Path(sys.argv[2])
    print(json.dumps(convert_case(folder, store))[:400])
