"""E18 Degraded telemetry: how do rankings degrade under realistic telemetry limits?

Question
    The lab uses full-fidelity telemetry: metrics every second, all logs, all spans, a 180 s
    decision window. Real systems scrape metrics every 15-60 s, deliver them late, sample logs and
    traces, and must decide fast. How much of Top-1 survives, and does the fusion of three signals
    survive better than each signal?

Hypothesis
    Metric ranking is robust to a coarser scrape interval up to 30 s but degrades at 60 s and
    with a 30 s decision deadline; log and trace rankings degrade fast when sampled to 1% because
    most services then have too few events; rank fusion (rrf) loses less than the weakest channel
    because the channels fail on different services.

CaseView cannot be changed, so a wrapper class Degraded(view, ...) in this module exposes the same
attributes and methods (cid, dataset, system, candidates, shift, has_logs, has_traces, pre, post,
logs, metrics, traces) and post-processes the frames:
    scrape k        keep every k-th metric row; the phase is crc32(cid) % k on the stored second
                    (view time + shift), so fault and control windows of one case use the same samples
    delay d         metric rows with t >= post_end - d are set to NaN (not yet available)
    log_frac f      keep a log line when a hash of its row index (and the case id) is below f
    trace_frac f    keep a span when a hash of its traceID is below f (all spans of a trace stay)
    post (0,L)      short decision deadline: the wrapper's post window ends at L, so every scorer
                    sees only [-300, L)

Metric scorer for degraded runs: signals.metric_table needs >= 5 finite samples per side. With a 60 s
scrape a 180 s post window has only 3 samples. This module copies the lines of metric_table
into `_metric_table` with ONE change: the minimum is 2 finite samples per side (MIN_SAMPLES).
The formula (median shift, robust sigma of pre, 10% relative floor, family floor of 1%) is
unchanged. signals.py is not edited. The full-fidelity baseline uses signals.metric_scores. With a
30 s post window and a 60 s scrape, 0 or 1 samples exist and the services get no score.

Variants (method m, degradation d, name "<m>__<d>"; only degradations that touch the method)
    full fidelity           metric_max_z (baseline), log_template_z, trace_latency, rrf_full
    metric                  scrape_15, scrape_30, scrape_60, delay_30, delay_60, deadline_60, deadline_30, realistic
    log_template_z          logs_10, logs_1, deadline_60, deadline_30, realistic
    trace_latency           traces_10, traces_1, deadline_60, deadline_30, realistic
    rrf                     every degradation above (rrf of the available channels; the other
                            channels stay at full fidelity unless the degradation touches them)
    realistic               scrape 30 s + delay 30 s + 10% logs + 10% traces together
    random_order            control: a pseudo-random order from a hash of case id and service (the floor)
The runner's control window gives the separation AUROC of each variant.

Support / refutation
    Support: Top-1 at scrape_30, logs_10, traces_10 stays within the bootstrap interval of the full
    fidelity variant. Refutation: the "realistic" variants fall to the random_order floor, which
    would mean that full-fidelity results do not transfer to real telemetry.
"""
from __future__ import annotations

import functools
import zlib

import numpy as np
import pandas as pd

from research.lab import signals

META = {"id": "e18", "title": "Degraded telemetry",
        "datasets": ["RE2-OB", "RE3-OB", "RE2-TT", "RE3-TT", "RE2-SS", "RE1-OB"],
        "baseline": "metric_max_z"}

MIN_SAMPLES = 2
STORED_LO = -720.0
DEGRADATIONS = {
    "scrape_15": {"scrape": 15}, "scrape_30": {"scrape": 30}, "scrape_60": {"scrape": 60},
    "delay_30": {"delay": 30.0}, "delay_60": {"delay": 60.0},
    "logs_10": {"log_frac": 0.10}, "logs_1": {"log_frac": 0.01},
    "traces_10": {"trace_frac": 0.10}, "traces_1": {"trace_frac": 0.01},
    "deadline_60": {"post": (0.0, 60.0)}, "deadline_30": {"post": (0.0, 30.0)},
    "realistic": {"scrape": 30, "delay": 30.0, "log_frac": 0.10, "trace_frac": 0.10},
}
TOUCHES = {"metric": {"scrape", "delay", "post"}, "log": {"log_frac", "post"}, "trace": {"trace_frac", "post"}}

_MULT1, _MULT2 = np.uint64(0x9E3779B97F4A7C15), np.uint64(0xBF58476D1CE4E5B9)


def _unit_hash(values: np.ndarray, seed: int) -> np.ndarray:
    """Deterministic hash of integers to [0,1)."""
    x = (values.astype(np.uint64) + np.uint64(seed)) * _MULT1
    x ^= x >> np.uint64(32)
    x = x * _MULT2
    x ^= x >> np.uint64(29)
    return (x >> np.uint64(11)).astype(np.float64) / float(1 << 53)


@functools.lru_cache(maxsize=600_000)
def _template(message: str) -> str:
    return signals.template(message)


class Degraded:
    """Same interface as core.CaseView, with degraded telemetry."""

    def __init__(self, view, scrape: int = 1, delay: float = 0.0, log_frac: float = 1.0,
                 trace_frac: float = 1.0, post=None):
        self._view = view
        self.cid, self.dataset, self.system = view.cid, view.dataset, view.system
        self.candidates, self.shift = view.candidates, view.shift
        self.has_logs, self.has_traces = view.has_logs, view.has_traces
        self.pre = view.pre
        self.post = tuple(post) if post else view.post
        self.scrape, self.delay, self.log_frac, self.trace_frac = int(scrape), float(delay), log_frac, trace_frac
        self._seed = zlib.crc32(view.cid.encode())

    def _range(self, lo, hi):
        return (self.pre[0] if lo is None else lo), (self.post[1] if hi is None else hi)

    def metrics(self, lo=None, hi=None) -> pd.DataFrame:
        lo, hi = self._range(lo, hi)
        frame = self._view.metrics(lo, hi)
        if self.scrape > 1 and len(frame):
            second = np.rint(frame.t.to_numpy(float) + self.shift).astype(np.int64)
            frame = frame.loc[(second - int(STORED_LO)) % self.scrape == self._seed % self.scrape]
        if self.delay > 0:
            late = (frame.t >= self.post[1] - self.delay).to_numpy()
            if late.any():
                frame = frame.copy()
                frame.loc[late, [c for c in frame.columns if c != "t"]] = np.nan
        return frame

    def logs(self, lo=None, hi=None) -> pd.DataFrame:
        lo, hi = self._range(lo, hi)
        frame = self._view.logs(lo, hi)
        if self.log_frac < 1.0 and len(frame):
            keep = _unit_hash(frame.index.to_numpy().astype(np.int64), self._seed) < self.log_frac
            frame = frame.loc[keep]
        return frame

    def traces(self, lo=None, hi=None) -> pd.DataFrame:
        lo, hi = self._range(lo, hi)
        frame = self._view.traces(lo, hi)
        if self.trace_frac < 1.0 and len(frame):
            ids = pd.Series(frame.traceID.unique())
            hashed = pd.util.hash_pandas_object(ids, index=False).to_numpy(np.uint64) ^ np.uint64(self._seed)
            kept = set(ids[(hashed >> np.uint64(11)).astype(np.float64) / float(1 << 53) < self.trace_frac])
            frame = frame.loc[frame.traceID.isin(kept)]
        return frame

    def release(self):
        self._view.release()


def _metric_table(view, rel_floor: float = 0.1, min_samples: int = MIN_SAMPLES) -> pd.DataFrame:
    """Copy of signals.metric_table (stat='median') with the sample minimum lowered to min_samples."""
    pre, post = view.pre, view.post
    frame = view.metrics(pre[0], post[1])
    before, after = frame.loc[frame.t < pre[1]], frame.loc[frame.t >= post[0]]
    rows = []
    for column in frame.columns:
        if column == "t":
            continue
        service, kind = signals.split_metric(column)
        if service not in view.candidates:
            continue
        a = before[column].to_numpy(dtype=float, na_value=np.nan)
        b = after[column].to_numpy(dtype=float, na_value=np.nan)
        a, b = a[np.isfinite(a)], b[np.isfinite(b)]
        row = {"service": service, "kind": kind, "metric": column}
        if len(a) >= min_samples and len(b) >= min_samples:
            level, shift = float(np.median(a)), float(np.median(b) - np.median(a))
            row.update({"level": level, "shift": shift, "sigma": signals.robust_sigma(a)})
        rows.append(row)
    table = pd.DataFrame(rows)
    if table.empty or "level" not in table:
        return pd.DataFrame(columns=["service", "kind", "metric", "z", "shift", "level", "sigma"])
    family = table.groupby("kind")["level"].transform(lambda s: s.abs().median())
    floor = np.maximum.reduce([table["sigma"].fillna(0).to_numpy(), rel_floor * table["level"].abs().fillna(0).to_numpy(),
                               0.01 * family.fillna(0).to_numpy() + 1e-9])
    table["z"] = table["shift"].abs() / floor
    return table


def _metric_scores_min2(view) -> dict:
    table = _metric_table(view).dropna(subset=["z"])
    return table.groupby("service")["z"].max().to_dict()


_CACHE: dict = {"cid": None, "data": {}}


def _channel(view, name: str, spec: dict) -> dict:
    """Score map of one channel under one degradation; cached for the current case window."""
    relevant = {k: v for k, v in spec.items() if k in TOUCHES[name]}
    if _CACHE["cid"] != view.cid:
        _CACHE["cid"], _CACHE["data"] = view.cid, {}
    key = (view.shift, name, tuple(sorted(relevant.items())))
    data = _CACHE["data"]
    if key not in data:
        if name == "metric":
            data[key] = signals.metric_scores(view) if not relevant else _metric_scores_min2(Degraded(view, **relevant))
        elif name == "log":
            data[key] = signals.log_scores(Degraded(view, **relevant), key=_template) if view.has_logs else {}
        else:
            data[key] = signals.trace_scores(Degraded(view, **relevant), what="latency") if view.has_traces else {}
    return data[key]


def _random_order(view) -> dict:
    seed = zlib.crc32(view.cid.encode())
    names = sorted(view.candidates)
    values = _unit_hash(np.arange(len(names)), seed)
    return dict(zip(names, map(float, values)))


def build(ctx):
    channels = ["metric"] + (["log"] if ctx.has_logs else []) + (["trace"] if ctx.has_traces else [])
    variants = {"metric_max_z": lambda v: _channel(v, "metric", {}),
                "random_order": _random_order}
    if ctx.has_logs:
        variants["log_template_z"] = lambda v: _channel(v, "log", {})
    if ctx.has_traces:
        variants["trace_latency"] = lambda v: _channel(v, "trace", {})
    names = {"metric": "metric_max_z", "log": "log_template_z", "trace": "trace_latency"}
    for label, spec in DEGRADATIONS.items():
        for channel in channels:
            if TOUCHES[channel] & set(spec):
                variants[f"{names[channel]}__{label}"] = lambda v, c=channel, s=spec: _channel(v, c, s)
    if len(channels) >= 2:
        def fused(view, spec):
            return signals.rrf([_channel(view, c, spec) for c in channels], view.candidates)
        variants["rrf_full"] = lambda v: fused(v, {})
        for label, spec in DEGRADATIONS.items():
            if any(TOUCHES[c] & set(spec) for c in channels):
                variants[f"rrf__{label}"] = lambda v, s=spec: fused(v, s)
    return variants
