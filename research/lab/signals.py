"""Shared per-service evidence from metrics, logs and traces.

All functions take a CaseView and read only telemetry. Scores are comparable
within one case: higher means a larger change after the boundary.
"""
from __future__ import annotations

import math
import re

import numpy as np
import pandas as pd

ERROR_WORDS = re.compile(r"error|exception|fail|fatal|panic|refused|timeout|timed out|unavailable|denied|"
                         r"traceback|\bwarn|severe|crash|killed|\b5\d\d\b", re.IGNORECASE)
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


def template(message: str, width: int = 12) -> str:
    """Source-free template: mask variable tokens and keep the first words."""
    text = message[:400]
    for pattern, replacement in _MASKS:
        text = pattern.sub(replacement, text)
    return " ".join(text.split()[:width])


def split_metric(column: str) -> tuple[str, str]:
    service, _, kind = column.rpartition("_")
    return service, kind


def robust_sigma(values: np.ndarray) -> float:
    median = np.median(values)
    mad = 1.4826 * np.median(np.abs(values - median))
    q75, q25 = np.percentile(values, [75, 25])
    return float(max(mad, (q75 - q25) / 1.349))


def metric_table(view, pre=None, post=None, stat: str = "median", rel_floor: float = 0.1) -> pd.DataFrame:
    """One row per metric: service, kind, signed shift, robust z.

    z = |shift| / max(robust sigma of pre, rel_floor*|pre level|, family floor).
    The family floor is 1% of the median pre level of the same metric kind over
    services; it stops a constant metric from producing an unbounded score.
    """
    pre = pre or view.pre
    post = post or view.post
    frame = view.metrics(pre[0], post[1])
    before, after = frame.loc[frame.t < pre[1]], frame.loc[frame.t >= post[0]]
    rows = []
    for column in frame.columns:
        if column == "t":
            continue
        service, kind = split_metric(column)
        if service not in view.candidates:
            continue
        a = before[column].to_numpy(dtype=float, na_value=np.nan)
        b = after[column].to_numpy(dtype=float, na_value=np.nan)
        n_a, n_b = len(a), len(b)
        a, b = a[np.isfinite(a)], b[np.isfinite(b)]
        row = {"service": service, "kind": kind, "metric": column, "n_pre": len(a), "n_post": len(b),
               "missing_pre": n_a - len(a), "missing_post": n_b - len(b)}
        if len(a) >= 5 and len(b) >= 5:
            center = np.median if stat == "median" else np.mean
            level, shift = float(center(a)), float(center(b) - center(a))
            row.update({"level": level, "shift": shift, "sigma": robust_sigma(a)})
        rows.append(row)
    table = pd.DataFrame(rows)
    if table.empty or "level" not in table:
        return pd.DataFrame(columns=["service", "kind", "metric", "z", "shift", "level", "sigma"])
    family = table.groupby("kind")["level"].transform(lambda s: s.abs().median())
    floor = np.maximum.reduce([table["sigma"].fillna(0).to_numpy(), rel_floor * table["level"].abs().fillna(0).to_numpy(),
                               0.01 * family.fillna(0).to_numpy() + 1e-9])
    table["z"] = table["shift"].abs() / floor
    return table


def metric_scores(view, kinds=None, **kwargs) -> dict:
    """Baseline metric score: the largest robust z over a service's metrics."""
    table = metric_table(view, **kwargs).dropna(subset=["z"])
    if kinds is not None:
        table = table.loc[table.kind.isin(kinds)]
    return table.groupby("service")["z"].max().to_dict()


def log_counts(view, pre=None, post=None, key=template) -> pd.DataFrame:
    """Rows: service, key, c_pre, c_post, error (keyword flag) for the two windows."""
    pre = pre or view.pre
    post = post or view.post
    logs = view.logs(pre[0], post[1])
    if logs.empty:
        return pd.DataFrame(columns=["service", "key", "c_pre", "c_post", "error"])
    unique = pd.Series(logs.message.unique())
    mapping = dict(zip(unique, unique.map(key)))
    keyed = logs.assign(key=logs.message.map(mapping), late=logs.t >= post[0], early=logs.t < pre[1])
    grouped = keyed.groupby(["service", "key"]).agg(c_pre=("early", "sum"), c_post=("late", "sum")).reset_index()
    grouped["error"] = grouped["key"].map(lambda k: bool(ERROR_WORDS.search(k)))
    return grouped


def poisson_z(c_pre, c_post, len_pre: float, len_post: float):
    """Signed variance-stabilized difference of two event rates."""
    return (c_post / len_post - c_pre / len_pre) / np.sqrt(c_post / len_post ** 2 + c_pre / len_pre ** 2
                                                           + 1.0 / (len_pre * len_post))


def log_scores(view, pre=None, post=None, key=template, errors_only: bool = False, how: str = "max") -> dict:
    """Per service: largest |rate z| over its templates (or the L2 norm)."""
    pre = pre or view.pre
    post = post or view.post
    table = log_counts(view, pre, post, key)
    if errors_only:
        table = table.loc[table.error]
    if table.empty:
        return {}
    z = poisson_z(table.c_pre.to_numpy(float), table.c_post.to_numpy(float), pre[1] - pre[0], post[1] - post[0])
    table = table.assign(z=np.abs(z))
    if how == "l2":
        return table.groupby("service")["z"].apply(lambda s: float(np.sqrt((s ** 2).sum()))).to_dict()
    return table.groupby("service")["z"].max().to_dict()


def is_error_status(status: pd.Series) -> pd.Series:
    """gRPC status 0 and HTTP 2xx/3xx are success; missing status is unknown (not an error)."""
    return status.notna() & ~((status == 0) | ((status >= 200) & (status < 400)))


def trace_scores(view, pre=None, post=None, what: str = "latency") -> dict:
    """Per service shift of span log-duration (robust z), error share or span count."""
    pre = pre or view.pre
    post = post or view.post
    spans = view.traces(pre[0], post[1])
    if spans.empty:
        return {}
    result = {}
    for service, group in spans.groupby("service"):
        a, b = group.loc[group.t < pre[1]], group.loc[group.t >= post[0]]
        if what == "count":
            result[service] = abs(float(poisson_z(len(a), len(b), pre[1] - pre[0], post[1] - post[0])))
            continue
        if len(a) < 5 or len(b) < 5:
            continue
        if what == "error":
            p0, p1 = is_error_status(a.status).mean(), is_error_status(b.status).mean()
            pooled = (p0 * len(a) + p1 * len(b)) / (len(a) + len(b))
            result[service] = float(abs(p1 - p0) / math.sqrt(max(pooled * (1 - pooled), 1e-4) * (1 / len(a) + 1 / len(b))))
        else:
            x, y = np.log1p(a.duration.to_numpy(float)), np.log1p(b.duration.to_numpy(float))
            x, y = x[np.isfinite(x)], y[np.isfinite(y)]
            if len(x) < 5 or len(y) < 5:
                continue
            result[service] = float(abs(np.median(y) - np.median(x)) / max(robust_sigma(x), 0.05))
    return result


def rank_normalize(scores: dict, candidates: list[str]) -> dict:
    """Map scores to (0,1]: 1 for the top service; missing services get 0."""
    present = [name for name in candidates if name in scores and math.isfinite(scores[name])]
    if not present:
        return {name: 0.0 for name in candidates}
    ranks = pd.Series({name: scores[name] for name in present}).rank(method="average", ascending=True)
    return {name: float(ranks[name] / len(present)) if name in ranks else 0.0 for name in candidates}


def rrf(channels: list[dict], candidates: list[str], k: float = 10.0) -> dict:
    """Reciprocal rank fusion with average ranks for ties; absent services add 0."""
    total = {name: 0.0 for name in candidates}
    for scores in channels:
        present = {name: scores[name] for name in candidates if name in scores and math.isfinite(scores[name])}
        if not present:
            continue
        ranks = pd.Series(present).rank(method="average", ascending=False)
        for name, rank in ranks.items():
            total[name] += 1.0 / (k + rank)
    return total
