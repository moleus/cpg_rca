"""E05 Exclusive (self) latency from the trace tree against inclusive per-service latency.

Question
    Does the parent/child structure of a trace localize a latency fault better than the plain
    per-service inclusive span duration? An inclusive duration of a service includes the time
    spent in its callees, so a slow leaf also makes all its callers slow. Self time removes the
    callee part and should point at the service that really spends the time.

Hypothesis
    Exclusive time puts the fault on the slow service, while inclusive latency spreads it over
    the whole call chain above it. If this is true, the exclusive variants beat `trace_latency`
    on delay / cpu faults, and the shuffled-tree control loses the gain.

Definitions (all numbers are label-free, computed from the pre window [-300, 0) and the post
window [0, 180) of the case)
    self time of a span = max(0, duration - sum of durations of its direct child spans).
        Children are spans of the same fetched range with parentSpanID == spanID. Parallel
        children can sum to more than the parent; the result is clipped at 0.
    robust z of a shift = |median(log1p x_post) - median(log1p x_pre)| / max(robust sigma(log1p x_pre), 0.05)
        This is the same statistic as signals.trace_scores(what="latency"). At least 5 values are
        needed in each window, otherwise the service (or edge) gets no score.

Variants
    metric_max_z          baseline, signals.metric_scores (largest metric robust z of the service).
    trace_latency         (1) inclusive: robust z of the service's span duration (signals.trace_scores).
    excl_z                (2) exclusive: robust z of the service's span self time (log1p of microseconds).
    excl_share            (3) exclusive share: the self time is summed per service in 10 s bins; the
                          share of the service in the total self time of the bin is the signal.
                          score = |median(post shares) - median(pre shares)| /
                                  max(robust sigma(pre shares), 0.1 * median(pre shares), 0.002).
    edge_callee_z         (4a) for every cross-service call (caller -> callee; graphs.trace_edges logic)
                          the robust z of the call duration; score(callee) = max over incoming edges.
                          The call duration is the callee-side server span for direct calls, and the
                          client span for calls whose callee exports no server span.
    edge_caller_excl      (4b) max(edge_callee_z[s], excl_z[s]): the callee gets the edge latency z, the
                          caller gets its own exclusive-time z (the caller part of the call is
                          its self time, not the child time).
    edge_gap              (4c) client-server gap, the feasible version. A gap exists only when the
                          client time and server time of the same call are both known: a span
                          whose only child is in another service. gap = max(0, parent duration -
                          child duration), z of log1p(gap) per (caller, callee) edge,
                          score(callee) = max over incoming edges. Parents with several children
                          are skipped because the gap cannot be separated from sibling work.
    Controls
    excl_shuf_s1, excl_shuf_s2
                          (5) the exclusive-time variant on a destroyed tree: inside every trace the
                          parentSpanID values are permuted among the spans of that trace (fixed seeds 1
                          and 2; a span cannot be its own parent). Durations, services and trace
                          sizes stay the same. If the gain of excl_z is real, these must fall to the
                          level of an arbitrary per-service duration statistic.
    edge_callee_z has no separate control; the e06/e07/e08 experiments carry the wrong-graph controls.

Support / refutation
    Support: excl_z or edge_* have a paired delta Top-1 against trace_latency with a bootstrap
    interval above 0 on delay / cpu cases and excl_shuf_* is clearly lower than excl_z.
    Refutation: excl_z is not better than trace_latency, or excl_shuf_* is as good as excl_z (the
    gain then comes from the duration statistic, not from the tree).
    Services that do not appear in the traces get no score (last place).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from research.lab import graphs, signals

META = {"id": "e05", "title": "Exclusive latency from the trace tree",
        "datasets": ["RE2-OB", "RE3-OB", "RE2-TT", "RE3-TT"], "baseline": "metric_max_z"}

BIN = 10.0  # seconds, bins of the share variant
_CACHE: dict = {}


def _memo(view, name, fn, limit=12):
    key = (view.dataset, view.cid, view.shift, name)
    if key not in _CACHE:
        while len(_CACHE) >= limit:
            _CACHE.pop(next(iter(_CACHE)))
        _CACHE[key] = fn()
    return _CACHE[key]


def _fast_edges(spans: pd.DataFrame, candidates) -> pd.DataFrame:
    """Same calls as graphs.trace_edges (checked in a smoke test) with the regex run on unique ops.

    Extra columns: spanID, parentSpanID of the child span, direct (True for a child span in another
    service, False for a client span that names a known callee).
    """
    columns = ["caller", "callee", "t", "duration", "status", "traceID", "op", "spanID", "parentSpanID", "direct"]
    if spans.empty:
        return pd.DataFrame(columns=columns)
    cand = set(candidates)
    first = spans.drop_duplicates("spanID")
    owner = pd.Series(first.service.to_numpy(), index=first.spanID.to_numpy())
    parent = spans.parentSpanID
    caller = parent.map(owner)
    mask = ((parent != "") & caller.notna() & (caller != spans.service)).to_numpy()
    direct = spans.loc[mask, ["t", "duration", "status", "traceID", "op", "spanID", "parentSpanID"]].copy()
    direct.insert(0, "callee", spans.service.to_numpy()[mask])
    direct.insert(0, "caller", caller.to_numpy()[mask])
    direct["direct"] = True
    uniq = spans.op.unique()
    target = spans.op.map({op: graphs.op_target(op, cand) for op in uniq})
    keep = (target.notna() & (target != spans.service)).to_numpy()
    named = spans.loc[keep, ["t", "duration", "status", "traceID", "op", "spanID", "parentSpanID"]].copy()
    named.insert(0, "callee", target.to_numpy()[keep])
    named.insert(0, "caller", spans.service.to_numpy()[keep])
    named["direct"] = False
    covered = pd.MultiIndex.from_frame(direct[["caller", "callee"]].drop_duplicates())
    inside = pd.MultiIndex.from_frame(named[["caller", "callee"]]).isin(covered)
    return pd.concat([direct, named.loc[~inside]], ignore_index=True)[columns]


def _prep(view):
    spans = view.traces(view.pre[0], view.post[1])
    if spans.empty:
        return None
    spans = spans[["t", "traceID", "spanID", "parentSpanID", "service", "op", "duration", "status"]].reset_index(drop=True)
    spans["post"] = (spans.t >= view.post[0]).to_numpy()
    spans["self"] = _self_time(spans, spans.parentSpanID.to_numpy())
    return spans


def _self_time(spans: pd.DataFrame, parent: np.ndarray) -> np.ndarray:
    duration = spans.duration.to_numpy(float)
    own = spans.spanID.to_numpy()
    ok = (parent != "") & (parent != own)
    child = pd.Series(duration[ok]).groupby(parent[ok]).sum()
    total = pd.Series(own).map(child).fillna(0.0).to_numpy()
    return np.maximum(duration - total, 0.0)


def _shuffled_self(spans: pd.DataFrame, seed: int) -> np.ndarray:
    """Self time with the parent links permuted inside each trace."""
    n = len(spans)
    codes = pd.factorize(spans.traceID)[0]
    parent = spans.parentSpanID.to_numpy()
    rng = np.random.default_rng(seed)
    first = np.lexsort((np.arange(n), codes))
    second = np.lexsort((rng.random(n), codes))
    permuted = np.empty(n, dtype=object)
    permuted[first] = parent[second]
    return _self_time(spans, permuted)


def _robust_z(x: np.ndarray, y: np.ndarray):
    x, y = x[np.isfinite(x)], y[np.isfinite(y)]
    if len(x) < 5 or len(y) < 5:
        return None
    return float(abs(np.median(y) - np.median(x)) / max(signals.robust_sigma(x), 0.05))


def _group_z(keys, values: np.ndarray, post: np.ndarray) -> dict:
    """Robust z of log1p(values) between pre and post for every group of `keys`."""
    frame = pd.DataFrame({"k": keys, "v": np.log1p(values), "post": post})
    result = {}
    for key, group in frame.groupby("k", sort=True):
        z = _robust_z(group.v.to_numpy()[~group.post.to_numpy()], group.v.to_numpy()[group.post.to_numpy()])
        if z is not None:
            result[key] = z
    return result


def _only(scores: dict, candidates) -> dict:
    allowed = set(candidates)
    return {k: v for k, v in scores.items() if k in allowed}


def _exclusive_z(view, self_time=None):
    spans = _memo(view, "prep", lambda: _prep(view))
    if spans is None:
        return {}
    values = spans["self"].to_numpy() if self_time is None else self_time
    return _only(_group_z(spans.service.to_numpy(), values, spans.post.to_numpy()), view.candidates)


def _excl(view):
    return _memo(view, "excl_z", lambda: _exclusive_z(view))


def _share(view):
    spans = _memo(view, "prep", lambda: _prep(view))
    if spans is None:
        return {}
    bins = np.floor((spans.t.to_numpy() - view.pre[0]) / BIN).astype(int)
    table = pd.Series(spans["self"].to_numpy()).groupby([bins, spans.service.to_numpy()]).sum().unstack(fill_value=0.0)
    table = table.loc[table.sum(axis=1) > 0]
    shares = table.div(table.sum(axis=1), axis=0)
    is_post = (view.pre[0] + BIN * shares.index.to_numpy()) >= view.post[0]
    if is_post.sum() < 3 or (~is_post).sum() < 3:
        return {}
    result = {}
    for service in shares.columns:
        a, b = shares.loc[~is_post, service].to_numpy(), shares.loc[is_post, service].to_numpy()
        level = float(np.median(a))
        floor = max(signals.robust_sigma(a), 0.1 * level, 0.002)
        result[service] = float(abs(np.median(b) - level) / floor)
    return _only(result, view.candidates)


def _edges(view):
    def make():
        spans = _memo(view, "prep", lambda: _prep(view))
        return _fast_edges(spans, view.candidates) if spans is not None else pd.DataFrame()
    return _memo(view, "edges", make)


def _edge_z(view):
    edges = _edges(view)
    if edges.empty:
        return {}
    post = (edges.t >= view.post[0]).to_numpy()
    pair = (edges.caller + " > " + edges.callee).to_numpy()
    per_edge = _group_z(pair, edges.duration.to_numpy(float), post)
    return _best_into_callee(per_edge, view.candidates)


def _best_into_callee(per_edge: dict, candidates) -> dict:
    result: dict = {}
    for key, z in per_edge.items():
        callee = key.split(" > ")[1]
        result[callee] = max(result.get(callee, 0.0), z)
    return _only(result, candidates)


def _edge_gap(view):
    spans = _memo(view, "prep", lambda: _prep(view))
    edges = _edges(view)
    if spans is None or edges.empty:
        return {}
    direct = edges.loc[edges.direct]
    first = spans.drop_duplicates("spanID").set_index("spanID")
    children = spans.loc[spans.parentSpanID != "", "parentSpanID"].value_counts()
    only = direct.loc[direct.parentSpanID.map(children) == 1]
    if only.empty:
        return {}
    gap = np.maximum(only.parentSpanID.map(first.duration).to_numpy(float) - only.duration.to_numpy(float), 0.0)
    pair = (only.caller + " > " + only.callee).to_numpy()
    per_edge = _group_z(pair, gap, (only.t >= view.post[0]).to_numpy())
    return _best_into_callee(per_edge, view.candidates)


def _caller_excl(view):
    edge, excl = _memo(view, "edge_z", lambda: _edge_z(view)), _excl(view)
    return {s: max(edge.get(s, 0.0), excl.get(s, 0.0)) for s in set(edge) | set(excl)}


def _shuffled(view, seed):
    spans = _memo(view, "prep", lambda: _prep(view))
    if spans is None:
        return {}
    return _exclusive_z(view, _memo(view, f"shuf{seed}", lambda: _shuffled_self(spans, seed)))


def build(ctx):
    variants = {"metric_max_z": lambda v: signals.metric_scores(v)}
    if not ctx.has_traces:
        return variants
    variants.update({
        "trace_latency": lambda v: signals.trace_scores(v, what="latency"),
        "excl_z": _excl,
        "excl_share": lambda v: _memo(v, "share", lambda: _share(v)),
        "edge_callee_z": lambda v: _memo(v, "edge_z", lambda: _edge_z(v)),
        "edge_caller_excl": _caller_excl,
        "edge_gap": lambda v: _memo(v, "gap", lambda: _edge_gap(v)),
        "excl_shuf_s1": lambda v: _shuffled(v, 1),
        "excl_shuf_s2": lambda v: _shuffled(v, 2),
    })
    return variants
