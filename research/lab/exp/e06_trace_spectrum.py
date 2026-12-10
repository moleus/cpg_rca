"""E06 Spectrum-based fault localization on traces (MicroRank / TraceRCA style).

Question
    Can the classic spectrum formulas, with traces as "tests" and services as "program
    elements", localize the root-cause service better than a per-service metric z-score?
    A trace is a failing test when it is abnormal. A service is covered by a trace when the
    trace passes through it. A faulty service should be covered by many abnormal traces and
    by few normal ones.

Hypothesis
    Coverage links abnormal end-to-end behaviour to the services that the abnormal traces share.
    This uses the call structure of every request, which a per-service statistic does not use.
    The expected strength is on error and latency faults that hit a subset of requests.

Trace labels (post window [0, 180) only; thresholds from the pre window [-300, 0))
    A trace belongs to the post window when its first span starts at t >= 0.
    Root span of a trace = a span with an empty parentSpanID, or whose parent span is not in the data.
        When a trace has several such spans, the one with the longest duration is the trace root.
    (a) error: the trace has a span with an error status (signals.is_error_status).
        TT spans have no status, so (a) is empty for TT.
    (b) slow: the root duration is above the 95th percentile of the pre-window root durations of
        the same root operation, group (service, op) of the root. A group with fewer than 20 pre
        roots uses the global 95th percentile of all pre roots.
    abnormal = (a) or (b). If no post trace is abnormal under the label, the variant returns {}.

Coverage
    A service is covered by a trace when the trace has a span of that service, or a call to it
    (the callee of a cross-service call, graphs.trace_edges logic, which also names callees that
    export no server span, such as the OB cart service). Services without any covered post trace
    get no score (last place).

Variants (ef / nf = abnormal traces that cover / miss the service, ep = normal traces that cover it)
    metric_max_z          baseline, signals.metric_scores.
    ochiai                ef / sqrt((ef + nf) * (ef + ep)), labels (a) or (b).
    tarantula             (ef/F) / (ef/F + ep/P), F = abnormal traces, P = normal traces.
    dstar2                ef^2 / (ep + nf), a zero denominator is replaced by 1e-9.
    share_diff            ef/F - ep/P (abnormal share minus normal share).
    ochiai_err_only       Ochiai with label (a) alone.
    ochiai_slow_only      Ochiai with label (b) alone.
    ochiai_op_max         operation-level Ochiai. A unit is (service, op); a trace covers it when it has a
                          span with this service and op, or a call to this callee and op. The service
                          score is the maximum over its units that are covered by at least 5 post traces
                          (a fixed minimum support that stops one-trace units from scoring 1.0).
    ochiai_op_max_nosupport  the same without the minimum support (shows the cost of the noise).
    Controls
    ochiai_perm_s1, ochiai_perm_s2
                          Ochiai with the abnormal labels permuted among the post traces (fixed seeds 1
                          and 2). The coverage and the number of abnormal traces stay. This must fall to
                          chance if the link between abnormal traces and the services they pass through
                          is the cause of the result.

Support / refutation
    Support: some formula beats metric_max_z with a bootstrap interval of the paired delta above 0, or
    adds complementary hits (many "better" cases), and the permuted-label control is much lower.
    Refutation: all formulas are at or below the metric baseline, or the permuted-label control
    matches them. A note on the evaluation: many services lie on the same traces (the entry service
    is on all of them), so ties are common; the runner shares ranks inside ties.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import sparse

from research.lab import graphs, signals

META = {"id": "e06", "title": "Spectrum-based fault localization on traces",
        "datasets": ["RE2-OB", "RE3-OB", "RE2-TT", "RE3-TT"], "baseline": "metric_max_z"}

MIN_PRE_ROOTS = 20
SLOW_QUANTILE = 0.95
MIN_SUPPORT = 5
_CACHE: dict = {}


def _memo(view, name, fn, limit=8):
    key = (view.dataset, view.cid, view.shift, name)
    if key not in _CACHE:
        while len(_CACHE) >= limit:
            _CACHE.pop(next(iter(_CACHE)))
        _CACHE[key] = fn()
    return _CACHE[key]


def _fast_edges(spans: pd.DataFrame, candidates) -> pd.DataFrame:
    """Same calls as graphs.trace_edges (op regex on unique ops only): caller, callee, traceID, op."""
    columns = ["caller", "callee", "traceID", "op"]
    if spans.empty:
        return pd.DataFrame(columns=columns)
    cand = set(candidates)
    first = spans.drop_duplicates("spanID")
    owner = pd.Series(first.service.to_numpy(), index=first.spanID.to_numpy())
    parent = spans.parentSpanID
    caller = parent.map(owner)
    mask = ((parent != "") & caller.notna() & (caller != spans.service)).to_numpy()
    direct = pd.DataFrame({"caller": caller.to_numpy()[mask], "callee": spans.service.to_numpy()[mask],
                           "traceID": spans.traceID.to_numpy()[mask], "op": spans.op.to_numpy()[mask]})
    target = spans.op.map({op: graphs.op_target(op, cand) for op in spans.op.unique()})
    keep = (target.notna() & (target != spans.service)).to_numpy()
    named = pd.DataFrame({"caller": spans.service.to_numpy()[keep], "callee": target.to_numpy()[keep],
                          "traceID": spans.traceID.to_numpy()[keep], "op": spans.op.to_numpy()[keep]})
    covered = pd.MultiIndex.from_frame(direct[["caller", "callee"]].drop_duplicates())
    inside = pd.MultiIndex.from_frame(named[["caller", "callee"]]).isin(covered)
    return pd.concat([direct, named.loc[~inside]], ignore_index=True)[columns]


def _matrix(rows: np.ndarray, cols: np.ndarray, n_rows: int, n_cols: int) -> sparse.csr_matrix:
    """Boolean coverage matrix with 1 for every unique (row, col) pair."""
    key = np.unique(rows.astype(np.int64) * n_cols + cols)
    data = np.ones(len(key), dtype=np.float64)
    return sparse.csr_matrix((data, (key // n_cols, key % n_cols)), shape=(n_rows, n_cols))


def _prepare(view):
    spans = view.traces(view.pre[0], view.post[1])
    if spans.empty:
        return None
    spans = spans[["t", "traceID", "spanID", "parentSpanID", "service", "op", "duration", "status"]].reset_index(drop=True)
    code, names = pd.factorize(spans.traceID)
    start = pd.Series(spans.t.to_numpy()).groupby(code).min().to_numpy()
    post_trace, pre_trace = start >= view.post[0], start < view.pre[1]
    if not post_trace.any():
        return None
    is_root = ((spans.parentSpanID == "") | ~spans.parentSpanID.isin(spans.spanID)).to_numpy()
    roots = spans.loc[is_root].assign(code=code[is_root]).sort_values("duration", ascending=False)
    roots = roots.drop_duplicates("code").set_index("code")
    # slow label (b): thresholds from the pre roots
    pre_roots = roots.loc[pre_trace[roots.index.to_numpy()]]
    slow = np.zeros(len(names), dtype=bool)
    if len(pre_roots):
        global_q = float(np.nanquantile(pre_roots.duration.to_numpy(float), SLOW_QUANTILE))
        grouped = pre_roots.groupby(["service", "op"]).duration
        table = pd.DataFrame({"n": grouped.size(), "q": grouped.quantile(SLOW_QUANTILE)})
        table.loc[table.n < MIN_PRE_ROOTS, "q"] = global_q
        key = pd.MultiIndex.from_frame(roots[["service", "op"]])
        threshold = table["q"].reindex(key).fillna(global_q).to_numpy()
        slow[roots.index.to_numpy()] = roots.duration.to_numpy(float) > threshold
    error = np.zeros(len(names), dtype=bool)
    bad = signals.is_error_status(spans.status).to_numpy()
    error[code[bad]] = True
    # coverage of the post traces
    post_index = np.full(len(names), -1, dtype=np.int64)
    post_codes = np.flatnonzero(post_trace)
    post_index[post_codes] = np.arange(len(post_codes))
    edges = _fast_edges(spans, view.candidates)
    edge_code = pd.Series(edges.traceID.to_numpy()).map(dict(zip(names, range(len(names))))).to_numpy()
    services = sorted(view.candidates)
    s_index = {s: i for i, s in enumerate(services)}
    in_post = post_index[code] >= 0
    svc = spans.service.map(s_index)
    use = in_post & svc.notna().to_numpy()
    e_post = post_index[edge_code] >= 0
    e_svc = edges.callee.map(s_index)
    e_use = e_post & e_svc.notna().to_numpy()
    rows = np.concatenate([post_index[code][use], post_index[edge_code][e_use]])
    cols = np.concatenate([svc.to_numpy()[use].astype(np.int64), e_svc.to_numpy()[e_use].astype(np.int64)])
    n_post = len(post_codes)
    service_cov = _matrix(rows, cols, n_post, len(services))
    # operation units: (service, op) of spans and (callee, op) of calls
    unit_service = np.concatenate([spans.service.to_numpy()[use], edges.callee.to_numpy()[e_use]])
    unit_op = np.concatenate([spans.op.to_numpy()[use], edges.op.to_numpy()[e_use]])
    unit_code, unit_names = pd.factorize(pd.Series(unit_service) + " | " + pd.Series(unit_op))
    unit_owner = pd.Series(unit_service).groupby(unit_code).first().to_numpy()
    op_cov = _matrix(rows, unit_code, n_post, len(unit_names))
    return {"services": services, "service_cov": service_cov, "op_cov": op_cov, "unit_owner": unit_owner,
            "error": error[post_codes], "slow": slow[post_codes], "n_post": n_post}


def _spectrum(cov: sparse.csr_matrix, abnormal: np.ndarray, formula: str):
    """(score array over columns, covered count array). Needs at least one abnormal trace."""
    a = abnormal.astype(np.float64)
    F, P = float(a.sum()), float(len(a) - a.sum())
    covered = np.asarray(cov.sum(axis=0)).ravel()
    ef = np.asarray(cov.T @ a).ravel()
    ep = covered - ef
    nf = F - ef
    with np.errstate(divide="ignore", invalid="ignore"):
        if formula == "ochiai":
            score = ef / np.sqrt((ef + nf) * (ef + ep))
        elif formula == "tarantula":
            fail, ok = ef / F, (ep / P if P > 0 else np.zeros_like(ep))
            score = fail / (fail + ok)
        elif formula == "dstar2":
            score = ef ** 2 / np.maximum(ep + nf, 1e-9)
        elif formula == "share_diff":
            score = ef / F - (ep / P if P > 0 else 0.0)
        else:
            raise ValueError(formula)
    return np.nan_to_num(score, nan=0.0, posinf=0.0, neginf=0.0), covered


def _service_scores(prep, formula, abnormal):
    if abnormal.sum() == 0:
        return {}
    score, covered = _spectrum(prep["service_cov"], abnormal, formula)
    return {s: float(score[i]) for i, s in enumerate(prep["services"]) if covered[i] > 0}


def _op_scores(prep, abnormal, min_support):
    if abnormal.sum() == 0:
        return {}
    score, covered = _spectrum(prep["op_cov"], abnormal, "ochiai")
    keep = covered >= max(min_support, 1)
    if not keep.any():
        return {}
    series = pd.Series(score[keep]).groupby(prep["unit_owner"][keep]).max()
    return {k: float(v) for k, v in series.items()}


def _variant(kind: str, **kw):
    def run(view):
        prep = _memo(view, "prep", lambda: _prepare(view))
        if prep is None:
            return {}
        both = prep["error"] | prep["slow"]
        if kind == "svc":
            return _service_scores(prep, kw["formula"], {"both": both, "err": prep["error"], "slow": prep["slow"]}[kw["labels"]])
        if kind == "op":
            return _op_scores(prep, both, kw["support"])
        permuted = np.random.default_rng(kw["seed"]).permutation(both)
        return _service_scores(prep, "ochiai", permuted)
    return run


def build(ctx):
    variants = {"metric_max_z": lambda v: signals.metric_scores(v)}
    if not ctx.has_traces:
        return variants
    variants.update({
        "ochiai": _variant("svc", formula="ochiai", labels="both"),
        "tarantula": _variant("svc", formula="tarantula", labels="both"),
        "dstar2": _variant("svc", formula="dstar2", labels="both"),
        "share_diff": _variant("svc", formula="share_diff", labels="both"),
        "ochiai_err_only": _variant("svc", formula="ochiai", labels="err"),
        "ochiai_slow_only": _variant("svc", formula="ochiai", labels="slow"),
        "ochiai_op_max": _variant("op", support=MIN_SUPPORT),
        "ochiai_op_max_nosupport": _variant("op", support=1),
        "ochiai_perm_s1": _variant("perm", seed=1),
        "ochiai_perm_s2": _variant("perm", seed=2),
    })
    return variants
