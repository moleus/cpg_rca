"""E08 Silent root cause: can neighbors plus a dependency graph localize a service that gives no own signal?

Question
    The root-cause service may be silent: its pod is dead, its monitoring is lost, or it is sampled out.
    The method does not know which service is silent. For every candidate s it computes a
    "leave-own-out" score from the OTHER services only. Can this neighbor-inferred score, alone or fused
    with the own metric score, rank the true root cause well?

Hypothesis
    A fault in s shows at its callers: calls to s become slow or fail as seen from the CLIENT side, and
    the callers' own metrics move. Callees of s are normal when s is the origin (they are anomalous when
    s only passes on a fault from below). So "evidence on the edges into s" minus "anomaly of the callees
    of s" points at s without reading any telemetry of s. A wrong graph should destroy this.

Evidence (all label-free; pre window [-300, 0), post window [0, 180))
    z_own(x)  = signals.metric_scores, the largest metric robust z of service x. A is a = log1p(z).
    Client-side call measures, from spans of the CALLER only (never the spans of the callee):
        (i)  client spans whose op names a known callee (OB: "hipstershop.CartService/GetCart"):
             caller = span service, callee = named service, duration and status of the client span;
        (ii) a parent span that has exactly one child span, and that child is in another service:
             the duration and status of the parent span are the client view of the call (this is how a
             TT call looks when there is no explicit client span). Approximate, because the parent can
             contain own work of the caller. A parent that is already in (i) is not counted twice.
        For each (caller, callee) pair with >= 5 calls in each window: latency z (as in e05: robust z of
        log1p duration) and error z (two-proportion z of the rise of the error share). e(c, s) =
        log1p(max(latency z, error z)).
    Edge evidence into s, from each caller c of s in the graph:
        e(c, s) when client calls c -> s were measured; otherwise a(c) * share(c -> s), where a(c) is the
        anomaly of the caller's own metrics (log1p z_own(c)) and share(c -> s) = weight(c -> s) /
        sum of weights of c's callees (pre-window call count in the trace graph; uniform in the static graph).
        into(s) = max over the callers c of s (0 when s has no caller).
    Callee anomaly: down(s) = mean over callees k of s of a(k), 0 when there is no callee with metrics.
    neighbor(s) = into(s) - down(s). The own score of s is never read for s. A service that is not in the
    graph gets no neighbor score.

Variants
    metric_max_z              (1) baseline, full telemetry: the own metric score.
    own_blind_trace           (2) neighbor(s) with the graph observed in the pre-window traces.
    own_blind_trace_noprop    the same without the callee term (into(s) only): ablation of "propagation".
    own_blind_static          (3) the same with the static code-derived graph (skipped when there is none).
    own_blind_static_noprop
    own_blind_trace_relabel_s1..s3, own_blind_static_relabel_s1..s3
                              (4) wrong-link controls: service identities permuted in the graph
                              (graphs.relabel, fixed seeds 1..3). The measured client evidence stays on
                              the real pairs, so the control only changes which services are linked.
                              If the neighbor idea is real, these fall to chance; if they stay close to
                              own_blind_trace, the score comes from the global anomaly level and not
                              from the link structure.
    hybrid_trace              (5) max(rank-normalized z_own, rank-normalized neighbor(s)) with the trace graph.
    hybrid_static             the same with the static graph.
    hybrid_trace_relabel_s1   hybrid on a wrong graph: shows the part of hybrid that is not the graph.
    drop_top1_no_graph        (6) simulation of a missed service without a graph: z_own with the top-1
                              service of metric_max_z removed (it gets no score, last place). A negative
                              control for metric_drop_topk.
    metric_drop_topk          (6) the same removal (k = 1: the service with the largest z_own, ties by
                              name; its metrics and its own client spans are not used anywhere) followed
                              by the hybrid_trace ranking. The removed service can come back through its
                              neighbor score. If it is the true cause, this measures how much of a silent
                              root cause the graph recovers; for a wrong top-1 it costs nothing.
    `own_blind_*` is the masked family: "for each candidate its own evidence is never used" is exactly the
    situation of a silent service, for every candidate at once. No label is needed for it.

Support / refutation
    Support: own_blind_trace (and static) is well above its relabel controls and above chance, hybrid_trace
    is not worse than metric_max_z, and metric_drop_topk beats drop_top1_no_graph.
    Refutation: relabel controls match own_blind, or hybrid_trace is not above the baseline, which means
    the graph adds nothing beyond own metrics. A weak own_blind with a good hybrid means the neighbor
    score only adds a tie-breaking signal.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from research.lab import graphs, signals

META = {"id": "e08", "title": "Silent root cause: neighbors and a graph without own telemetry",
        "datasets": ["RE2-OB", "RE3-OB", "RE2-TT", "RE3-TT"], "baseline": "metric_max_z"}

MIN_CALLS = 5
_CACHE: dict = {}
SEP = " > "


def _memo(view, name, fn, limit=8):
    key = (view.dataset, view.cid, view.shift, name)
    if key not in _CACHE:
        while len(_CACHE) >= limit:
            _CACHE.pop(next(iter(_CACHE)))
        _CACHE[key] = fn()
    return _CACHE[key]


def _evidence(view):
    """Pre-window trace graph and client-side pair evidence (no telemetry of any callee)."""
    spans = view.traces(view.pre[0], view.post[1])
    if spans.empty:
        return None
    spans = spans[["t", "traceID", "spanID", "parentSpanID", "service", "op", "duration", "status"]].reset_index(drop=True)
    cand = set(view.candidates)
    first = spans.drop_duplicates("spanID")
    owner = pd.Series(first.service.to_numpy(), index=first.spanID.to_numpy())
    parent = spans.parentSpanID
    caller = parent.map(owner)
    mask = ((parent != "") & caller.notna() & (caller != spans.service)).to_numpy()
    direct = pd.DataFrame({"caller": caller.to_numpy()[mask], "callee": spans.service.to_numpy()[mask],
                           "t": spans.t.to_numpy()[mask], "parent": parent.to_numpy()[mask]})
    target = spans.op.map({op: graphs.op_target(op, cand) for op in spans.op.unique()})
    keep = (target.notna() & (target != spans.service)).to_numpy()
    named = pd.DataFrame({"caller": spans.service.to_numpy()[keep], "callee": target.to_numpy()[keep],
                          "t": spans.t.to_numpy()[keep], "duration": spans.duration.to_numpy(float)[keep],
                          "status": spans.status.to_numpy(float)[keep], "spanID": spans.spanID.to_numpy()[keep]})
    # graph of the pre window: the calls of graphs.trace_edges
    covered = pd.MultiIndex.from_frame(direct[["caller", "callee"]].drop_duplicates())
    extra = named.loc[~pd.MultiIndex.from_frame(named[["caller", "callee"]]).isin(covered)]
    calls = pd.concat([direct[["caller", "callee", "t"]], extra[["caller", "callee", "t"]]], ignore_index=True)
    calls = calls.loc[(calls.t < view.pre[1]) & calls.caller.isin(cand) & calls.callee.isin(cand)]
    graph: dict = {}
    for (a, b), count in calls.groupby(["caller", "callee"]).size().items():
        graph.setdefault(a, {})[b] = int(count)
    # client measures: (i) named client spans, (ii) parents with exactly one child in another service
    children = spans.loc[spans.parentSpanID != "", "parentSpanID"].value_counts()
    single = direct.loc[direct.parent.map(children) == 1]
    single = single.loc[~single.parent.isin(named.spanID)].drop_duplicates(["parent", "callee"])
    info = first.set_index("spanID")
    client_ii = pd.DataFrame({"caller": single.caller.to_numpy(), "callee": single.callee.to_numpy(),
                              "t": single.t.to_numpy(),
                              "duration": single.parent.map(info.duration).to_numpy(float),
                              "status": single.parent.map(info.status).to_numpy(float)})
    clients = pd.concat([named[["caller", "callee", "t", "duration", "status"]], client_ii], ignore_index=True)
    clients = clients.loc[clients.caller.isin(cand) & clients.callee.isin(cand)]
    pairs: dict = {}
    if not clients.empty:
        clients["key"] = clients.caller + SEP + clients.callee
        clients["post"] = clients.t >= view.post[0]
        clients["error"] = signals.is_error_status(clients.status)
        for key, group in clients.groupby("key", sort=True):
            before, after = group.loc[~group.post], group.loc[group.post]
            if len(before) < MIN_CALLS or len(after) < MIN_CALLS:
                continue
            x, y = np.log1p(before.duration.to_numpy(float)), np.log1p(after.duration.to_numpy(float))
            x, y = x[np.isfinite(x)], y[np.isfinite(y)]
            if len(x) < MIN_CALLS or len(y) < MIN_CALLS:
                continue
            latency = abs(np.median(y) - np.median(x)) / max(signals.robust_sigma(x), 0.05)
            p0, p1 = float(before.error.mean()), float(after.error.mean())
            pooled = (p0 * len(before) + p1 * len(after)) / (len(before) + len(after))
            error = (p1 - p0) / math.sqrt(max(pooled * (1 - pooled), 1e-4) * (1 / len(before) + 1 / len(after)))
            a, b = key.split(SEP)
            pairs[(a, b)] = float(math.log1p(max(latency, error, 0.0)))
    return {"graph": graph, "pairs": pairs}


def _own(view) -> dict:
    return _memo(view, "own", lambda: {k: float(v) for k, v in signals.metric_scores(view).items() if math.isfinite(v)})


def _neighbors(graph: dict, own: dict, pairs: dict, candidates, propagate: bool = True) -> dict:
    """neighbor(s) = into(s) - down(s); never reads own[s] or any span of s."""
    cand = set(candidates)
    reverse = graphs.reverse(graph)
    out_total = {c: float(sum(w.values())) for c, w in graph.items()}
    anomaly = {k: math.log1p(v) for k, v in own.items()}
    result = {}
    for s in sorted(graphs.nodes_of(graph) & cand):
        values = []
        for c, weight in reverse.get(s, {}).items():
            if (c, s) in pairs:
                values.append(pairs[(c, s)])
            elif c in anomaly:
                values.append(anomaly[c] * weight / out_total[c])
        into = max(values) if values else 0.0
        below = [anomaly[k] for k in graph.get(s, {}) if k in anomaly]
        down = float(np.mean(below)) if below and propagate else 0.0
        result[s] = float(into - down)
    return result


def _hybrid(own: dict, neighbor: dict, candidates) -> dict:
    a, b = signals.rank_normalize(own, list(candidates)), signals.rank_normalize(neighbor, list(candidates))
    return {s: max(a[s], b[s]) for s in candidates}


def _top1(own: dict):
    return sorted(own.items(), key=lambda kv: (-kv[1], kv[0]))[0][0] if own else None


def _graph(view, source: str):
    ev = _memo(view, "evidence", lambda: _evidence(view))
    if ev is None:
        return None, {}
    if source == "static":
        return graphs.static_graph(view.system), ev["pairs"]
    return ev["graph"], ev["pairs"]


def _blind(view, source: str, propagate: bool = True, relabel: int | None = None, hybrid: bool = False):
    graph, pairs = _graph(view, source)
    if not graph:
        return {}
    if relabel:
        graph = graphs.relabel(graph, view.candidates, relabel)
    own = _own(view)
    neighbor = _neighbors(graph, own, pairs, view.candidates, propagate)
    return _hybrid(own, neighbor, view.candidates) if hybrid else neighbor


def _drop(view, with_graph: bool):
    own = _own(view)
    top = _top1(own)
    if top is None:
        return {}
    reduced = {k: v for k, v in own.items() if k != top}
    if not with_graph:
        return reduced
    graph, pairs = _graph(view, "trace")
    if not graph:
        return reduced
    pairs = {pair: v for pair, v in pairs.items() if pair[0] != top}
    return _hybrid(reduced, _neighbors(graph, reduced, pairs, view.candidates), view.candidates)


def build(ctx):
    variants = {"metric_max_z": lambda v: signals.metric_scores(v)}
    if not ctx.has_traces:
        return variants
    static = graphs.static_graph(ctx.system) is not None
    variants["own_blind_trace"] = lambda v: _blind(v, "trace")
    variants["own_blind_trace_noprop"] = lambda v: _blind(v, "trace", propagate=False)
    if static:
        variants["own_blind_static"] = lambda v: _blind(v, "static")
        variants["own_blind_static_noprop"] = lambda v: _blind(v, "static", propagate=False)
    for seed in (1, 2, 3):
        variants[f"own_blind_trace_relabel_s{seed}"] = lambda v, seed=seed: _blind(v, "trace", relabel=seed)
        if static:
            variants[f"own_blind_static_relabel_s{seed}"] = lambda v, seed=seed: _blind(v, "static", relabel=seed)
    variants["hybrid_trace"] = lambda v: _blind(v, "trace", hybrid=True)
    if static:
        variants["hybrid_static"] = lambda v: _blind(v, "static", hybrid=True)
    variants["hybrid_trace_relabel_s1"] = lambda v: _blind(v, "trace", relabel=1, hybrid=True)
    variants["drop_top1_no_graph"] = lambda v: _drop(v, False)
    variants["metric_drop_topk"] = lambda v: _drop(v, True)
    return variants
