"""E07 Edge observability: group testing on a dependency graph with entry-service telemetry only.

IMPORTANT: this experiment uses NO telemetry of the internal services in the post window.
    The only post-window evidence is the root spans of the entry service (their duration and error
    status). Everything else is the pre-window structure: which services the traces of each entry
    operation touch (pre window, before the fault), or the static service graph. Metrics and logs
    are not used, except by the baseline `metric_max_z`, which is there for comparison only.

Question
    When a service is visible only at the edge of the system (the entry service, which owns most root
    spans: frontend in OB, a gateway-like service in TT), can a dependency graph find the root cause by
    group testing? Every entry operation is a test. If the operation is slow or fails, the root cause is
    one of the services it reaches; if it is healthy, the services it reaches are less likely. This is
    the same logic as spectrum-based localization (e06), but without any post-window trace of the
    internal services, so the graph does all the work.

Hypothesis
    The graph carries enough information to rank services from entry-operation health alone. If the
    hypothesis is false, the wrong-graph controls (services permuted) will rank as well as the real
    reach sets, and `entry_only_no_graph` (which can only name the entry service) will stay near 0.

Entry operations
    Root span = a span with an empty parentSpanID, or whose parent is not in the data. A trace has one
    root: the longest root span (the same rule as e06). Export spans of the telemetry collector
    ("opentelemetry.proto.collector") are not requests and are dropped.
    Entry service = the service that owns most trace roots in the pre window (ties: smaller name).
    In TT the roots are spread over several services (the real gateway exports no spans), so the entry
    service there is only the largest of several root owners and `entry` mode has few tests.
    Operation key (mode `entry`, the default variants) = the root op of root spans of the entry service.
    In OB all frontend roots have the same op name, so mode `entry` has ONE test and its reach is a
    constant: the linear and ochiai scores tie over everything that the frontend reaches. Two extension
    modes exist to make the test more than one bit (they are labelled, not part of the spec):
      `sig`      key = root op + the set of callee services of the direct children of the root span
                 (calls made by the entry service itself; no internal-service telemetry);
      `allroots` key = (service, op) of the root spans of ANY service. This uses the root spans of the
                 internal services too and so breaks the entry-only rule; it exists because in TT the
                 root spans are spread over many services. Read it as an upper bound.
    Anomaly indicators per key (needs >= 10 roots in each window):
      latency z = |median log1p(duration post) - median log1p(duration pre)| / max(robust sigma pre, 0.05)
      error z   = two-proportion z of the error share (rise only), signals.is_error_status
      a_op = max(latency z, error z). The key is failing when a_op >= 3, healthy otherwise.
      Keys with fewer than 10 roots in a window are not tests.

Reachability
    R1  services seen in the pre-window traces of the key (spans of the service, or a client call to it,
        graphs.trace_edges logic). frac(op, s) = share of the pre traces of the key that reach s.
    R2  static graph descendants of the entry service plus the entry (graphs.static_graph; skipped when
        the system has no static graph). The set is the same for every operation (coarse).
    R3  wrong control: R1 with service identities permuted (same permutation rule as graphs.relabel,
        seeds 1..3 as separate variants).

Scores (failing set F, healthy set H, reach M[op, s] in {0,1} or the fraction frac)
    linear   score(s) = sum_{op in F} w_op M[op, s] - mean_{op in H} M[op, s],   w_op = a_op / sum_F a
             (w' is 1/|H|: every healthy test has the same weight). Without failing keys: {}.
    ochiai   ef = sum_F M, ep = sum_H M, nf = |F| - ef, score = ef / sqrt((ef + nf) (ef + ep)).
    Services that no key reaches get no score (last place).

Variants
    metric_max_z                baseline (full-telemetry metrics), for comparison only.
    entry_only_no_graph         only the entry service gets a score (max a_op of failing keys). Expected near 0.
    r1_linear, r1_ochiai        R1 binary reach.
    r1_weighted_linear, r1_weighted_ochiai   R1 with the call fraction as weight.
    r1_linear_frac05, r1_ochiai_frac05       R1 binary, but only services reached by >= 5% of the traces.
    r2_reach                    R2 (tie over all descendants: shows what the static set alone gives).
    r2_depth                    R2 ranked by hop distance from the entry (closer is higher): a pure prior.
    r1_linear_relabel_s1..s3, r1_ochiai_relabel_s1..s3   R3 controls on mode `entry`.
    r1sig_*, r1all_*            the same on the extension modes (linear, ochiai, weighted_linear, controls s1..s3 of linear).

Support / refutation
    Support: R1 variants beat entry_only_no_graph clearly and beat their relabel controls with a paired
    interval above 0; R1-weighted is the best of the family; r2 is below R1 (the observed graph carries
    more than the static set). Refutation: relabel controls match R1, or R1 does not beat r2_depth.
    Expect a weak result in OB mode `entry` (one test) and in TT (few entry operations).
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from research.lab import graphs, signals

META = {"id": "e07", "title": "Edge observability: group testing with entry-service telemetry only",
        "datasets": ["RE2-OB", "RE3-OB", "RE2-TT", "RE3-TT"], "baseline": "metric_max_z"}

MIN_ROOTS = 10
FAIL_Z = 3.0
_CACHE: dict = {}


def _memo(view, name, fn, limit=8):
    key = (view.dataset, view.cid, view.shift, name)
    if key not in _CACHE:
        while len(_CACHE) >= limit:
            _CACHE.pop(next(iter(_CACHE)))
        _CACHE[key] = fn()
    return _CACHE[key]


def _callees(spans: pd.DataFrame, candidates) -> pd.DataFrame:
    """Calls as in graphs.trace_edges, reduced to traceID, caller span id (parentSpanID), callee.

    A call is a child span in another service, or a span whose op names a known callee.
    """
    cand = set(candidates)
    first = spans.drop_duplicates("spanID")
    owner = pd.Series(first.service.to_numpy(), index=first.spanID.to_numpy())
    parent = spans.parentSpanID
    caller = parent.map(owner)
    mask = ((parent != "") & caller.notna() & (caller != spans.service)).to_numpy()
    direct = pd.DataFrame({"caller": caller.to_numpy()[mask], "callee": spans.service.to_numpy()[mask],
                           "traceID": spans.traceID.to_numpy()[mask], "parent": parent.to_numpy()[mask]})
    target = spans.op.map({op: graphs.op_target(op, cand) for op in spans.op.unique()})
    keep = (target.notna() & (target != spans.service)).to_numpy()
    named = pd.DataFrame({"caller": spans.service.to_numpy()[keep], "callee": target.to_numpy()[keep],
                          "traceID": spans.traceID.to_numpy()[keep], "parent": parent.to_numpy()[keep]})
    covered = pd.MultiIndex.from_frame(direct[["caller", "callee"]].drop_duplicates())
    inside = pd.MultiIndex.from_frame(named[["caller", "callee"]]).isin(covered)
    return pd.concat([direct, named.loc[~inside]], ignore_index=True)


def _two_proportion_rise(p0: float, n0: int, p1: float, n1: int) -> float:
    pooled = (p0 * n0 + p1 * n1) / (n0 + n1)
    return float((p1 - p0) / math.sqrt(max(pooled * (1 - pooled), 1e-4) * (1 / n0 + 1 / n1)))


def _prepare(view):
    spans = view.traces(view.pre[0], view.post[1])
    if spans.empty:
        return None
    spans = spans.loc[~spans.op.str.contains("opentelemetry.proto.collector", regex=False)]
    spans = spans[["t", "traceID", "spanID", "parentSpanID", "service", "op", "duration", "status"]].reset_index(drop=True)
    if spans.empty:
        return None
    code, names = pd.factorize(spans.traceID)
    is_root = ((spans.parentSpanID == "") | ~spans.parentSpanID.isin(spans.spanID)).to_numpy()
    if not is_root.any():
        return None
    roots = spans.loc[is_root].assign(code=code[is_root]).sort_values(["duration", "spanID"], ascending=[False, True])
    roots = roots.drop_duplicates("code").sort_values("t").reset_index(drop=True)
    roots["error"] = signals.is_error_status(roots.status).to_numpy()
    roots["post"] = (roots.t >= view.post[0]).to_numpy()
    counts = roots.loc[~roots.post].groupby("service").size()
    if counts.empty:
        return None
    entry = str(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[0][0])  # ties: smaller name
    # signature of the calls that the root span itself makes (children of the root span)
    calls = _callees(spans, view.candidates)
    calls = calls.loc[calls.parent.isin(roots.spanID)]
    pairs = calls[["parent", "callee"]].drop_duplicates().sort_values(["parent", "callee"])
    signature = pairs.groupby("parent").callee.agg(",".join)
    roots["sig"] = roots.spanID.map(signature).fillna("-")
    return {"spans": spans, "code": code, "names": names, "roots": roots, "entry": entry}


def _tests(view, prep, mode: str):
    """Per-key tests: DataFrame key, a (anomaly), n_pre; plus the roots table with a key column."""
    roots = prep["roots"]
    if mode == "entry":
        roots = roots.loc[roots.service == prep["entry"]].assign(key=lambda d: d.op)
    elif mode == "sig":
        roots = roots.loc[roots.service == prep["entry"]].assign(key=lambda d: d.op + " | " + d.sig)
    else:
        roots = roots.assign(key=lambda d: d.service + " :: " + d.op)
    rows = []
    for key, group in roots.groupby("key", sort=True):
        before, after = group.loc[~group.post], group.loc[group.post]
        if len(before) < MIN_ROOTS or len(after) < MIN_ROOTS:
            continue
        x, y = np.log1p(before.duration.to_numpy(float)), np.log1p(after.duration.to_numpy(float))
        x, y = x[np.isfinite(x)], y[np.isfinite(y)]
        if len(x) < MIN_ROOTS or len(y) < MIN_ROOTS:
            continue
        latency = abs(np.median(y) - np.median(x)) / max(signals.robust_sigma(x), 0.05)
        error = _two_proportion_rise(float(before.error.mean()), len(before), float(after.error.mean()), len(after))
        rows.append({"key": key, "latency_z": float(latency), "error_z": error, "a": max(float(latency), error),
                     "n_pre": len(before)})
    return pd.DataFrame(rows, columns=["key", "latency_z", "error_z", "a", "n_pre"]), roots


def _reach(view, prep, tests: pd.DataFrame, roots: pd.DataFrame):
    """Matrix frac[key, service] over the pre-window traces of each key; services sorted by name."""
    services = sorted(view.candidates)
    s_index = {s: i for i, s in enumerate(services)}
    k_index = {k: i for i, k in enumerate(tests.key)}
    pre_roots = roots.loc[~roots.post & roots.key.isin(k_index)]
    key_of_code = np.full(len(prep["names"]), -1, dtype=np.int64)
    key_of_code[pre_roots.code.to_numpy()] = pre_roots.key.map(k_index).to_numpy()
    spans, code = prep["spans"], prep["code"]
    svc = spans.service.map(s_index)
    use = (svc.notna().to_numpy()) & (key_of_code[code] >= 0)
    calls = _callees(spans, view.candidates)
    c_code = pd.Series(calls.traceID.to_numpy()).map(dict(zip(prep["names"], range(len(prep["names"]))))).to_numpy()
    c_svc = calls.callee.map(s_index)
    c_use = c_svc.notna().to_numpy() & (key_of_code[c_code] >= 0)
    all_code = np.concatenate([code[use], c_code[c_use].astype(np.int64)])
    all_svc = np.concatenate([svc.to_numpy()[use].astype(np.int64), c_svc.to_numpy()[c_use].astype(np.int64)])
    unique = np.unique(all_code * len(services) + all_svc)
    u_code, u_svc = unique // len(services), unique % len(services)
    matrix = np.zeros((len(tests), len(services)))
    np.add.at(matrix, (key_of_code[u_code], u_svc), 1.0)
    traces = np.bincount(key_of_code[pre_roots.code.to_numpy()], minlength=len(tests)).astype(float)
    return services, matrix / np.maximum(traces, 1.0)[:, None]


def _linear(a: np.ndarray, M: np.ndarray, failing: np.ndarray) -> np.ndarray:
    weight = a[failing] / a[failing].sum()
    score = weight @ M[failing]
    if (~failing).any():
        score = score - M[~failing].mean(axis=0)
    return score


def _ochiai(M: np.ndarray, failing: np.ndarray) -> np.ndarray:
    ef, ep = M[failing].sum(axis=0), M[~failing].sum(axis=0)
    with np.errstate(divide="ignore", invalid="ignore"):
        score = ef / np.sqrt(failing.sum() * (ef + ep))
    return np.nan_to_num(score, nan=0.0)


def _mapping(candidates, seed: int) -> dict:
    """The permutation that graphs.relabel applies."""
    names = sorted(candidates)
    shuffled = list(np.random.default_rng(seed).permutation(names))
    return dict(zip(names, shuffled))


def _state(view, mode: str):
    def make():
        prep = _memo(view, "prep", lambda: _prepare(view))
        if prep is None:
            return None
        tests, roots = _tests(view, prep, mode)
        if tests.empty:
            return None
        services, frac = _reach(view, prep, tests, roots)
        return {"entry": prep["entry"], "tests": tests, "services": services, "frac": frac}
    return _memo(view, "state-" + mode, make)


def _scored(view, mode: str, form: str, reach: str = "binary", relabel: int | None = None) -> dict:
    state = _state(view, mode)
    if state is None:
        return {}
    a = state["tests"].a.to_numpy()
    failing = a >= FAIL_Z
    if not failing.any():
        return {}
    frac = state["frac"]
    M = {"binary": (frac > 0).astype(float), "weighted": frac, "frac05": (frac >= 0.05).astype(float)}[reach]
    score = _linear(a, M, failing) if form == "linear" else _ochiai(M, failing)
    reached = (M > 0).any(axis=0)
    names = state["services"]
    mapping = _mapping(view.candidates, relabel) if relabel else {s: s for s in names}
    return {mapping[s]: float(score[i]) for i, s in enumerate(names) if reached[i]}


def _entry_only(view) -> dict:
    state = _state(view, "entry")
    if state is None:
        return {}
    a = state["tests"].a.to_numpy()
    return {state["entry"]: float(a[a >= FAIL_Z].max())} if (a >= FAIL_Z).any() else {}


def _static(view, depth: bool):
    state = _state(view, "entry")
    graph = graphs.static_graph(view.system)
    if state is None or graph is None:
        return {}
    a = state["tests"].a.to_numpy()
    if not (a >= FAIL_Z).any():
        return {}
    entry = state["entry"]
    hops, frontier, seen = {entry: 0}, [entry], {entry}
    while frontier:
        nxt = []
        for node in sorted(frontier):
            for callee in sorted(graph.get(node, {})):
                if callee not in seen:
                    seen.add(callee)
                    hops[callee] = hops[node] + 1
                    nxt.append(callee)
        frontier = nxt
    return {s: (1.0 / (1 + h) if depth else 1.0) for s, h in hops.items() if s in set(view.candidates)}


def build(ctx):
    variants = {"metric_max_z": lambda v: signals.metric_scores(v)}
    if not ctx.has_traces:
        return variants

    def make(mode, form, **kw):
        return lambda v: _scored(v, mode, form, **kw)

    variants["entry_only_no_graph"] = _entry_only
    variants.update({
        "r1_linear": make("entry", "linear"),
        "r1_ochiai": make("entry", "ochiai"),
        "r1_weighted_linear": make("entry", "linear", reach="weighted"),
        "r1_weighted_ochiai": make("entry", "ochiai", reach="weighted"),
        "r1_linear_frac05": make("entry", "linear", reach="frac05"),
        "r1_ochiai_frac05": make("entry", "ochiai", reach="frac05"),
    })
    if graphs.static_graph(ctx.system) is not None:
        variants["r2_reach"] = lambda v: _static(v, False)
        variants["r2_depth"] = lambda v: _static(v, True)
    for seed in (1, 2, 3):
        variants[f"r1_linear_relabel_s{seed}"] = make("entry", "linear", relabel=seed)
        variants[f"r1_ochiai_relabel_s{seed}"] = make("entry", "ochiai", relabel=seed)
    for mode, name in (("sig", "r1sig"), ("allroots", "r1all")):
        variants[f"{name}_linear"] = make(mode, "linear")
        variants[f"{name}_ochiai"] = make(mode, "ochiai")
        variants[f"{name}_weighted_linear"] = make(mode, "linear", reach="weighted")
        for seed in (1, 2, 3):
            variants[f"{name}_linear_relabel_s{seed}"] = make(mode, "linear", relabel=seed)
    return variants
