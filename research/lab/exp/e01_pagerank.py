"""E01 Personalized PageRank (random walk with restart) over a service graph.

Question: does a dependency graph improve root-cause ranking when it
redistributes per-service anomaly scores with a random walk (MonitorRank and
MicroRCA style)?

Hypothesis: a fault in a callee is also seen by its callers. A walk that
starts from the anomalous services and moves from caller to callee (blame flows
to dependencies) concentrates mass on the service that is blamed by many
anomalous callers, which is the root. The reversed walk is the opposite
hypothesis.

Node anomaly: the plain metric score (`signals.metric_scores`, max robust z) or
the log score (`signals.log_scores`). The personalization vector is the score
divided by the sum of the scores over the candidate services. Services without
a score have personalization 0.

Walk: power iteration with numpy on the row-normalized adjacency matrix.
Dangling nodes (no out-edge in the walk direction) restart with the
personalization vector. All candidates are nodes, so a service that is not in
the graph is a dangling node: its final mass is a monotone function of its own
personalization. Without any edge the stationary vector is exactly the
personalization, so the no-graph variant has the baseline order.

Variants, for each family F in {metric, log}:
  ppr_F_none_r15 / _r50                 no graph (sanity; same order as base)
  ppr_F_{trace,static}_{fwd,rev}_r{15,50}
        graph from pre-window traces / code; fwd = caller -> callee, rev = callee -> caller;
        restart probability 0.15 and 0.5
  ppr_F_{trace,static}corr_fwd_r{15,50}
        forward walk, edge weight = |Pearson| between the caller's latency-90 metric and
        the callee's best-correlated metric over the full window [-300, 180); weight 1
        when a series is missing; weights are floored at 0.01
  ppr_F_rl{1,2,3}_{fwd,rev}_r{15,50}
        NEGATIVE CONTROL: trace graph with service identities permuted (seeds 1, 2, 3)
  metric_max_z, log_max_z               plain scores (baseline is metric_max_z)
Edge weights are 1 in all variants except the "corr" ones (call counts are not used).
The static variants exist only when graphdata has a graph for the system.

Support: trace/static forward variants beat the baseline with a paired
confidence interval above 0, and the relabel controls do not. The corr weights
use the fault window, as in MicroRCA; they use no labels.
Refutation: relabel controls match the real graph, or no graph variant beats
the baseline, or the reversed walk is as good as the forward walk.
"""
import warnings

import numpy as np

from research.lab import graphs, signals

META = {"id": "e01", "title": "Personalized PageRank over dependency graphs",
        "datasets": ["RE2-OB", "RE3-OB", "RE2-TT", "RE3-TT"], "baseline": "metric_max_z"}

SEEDS = (1, 2, 3)
RESTARTS = {"r15": 0.15, "r50": 0.5}
WEIGHT_FLOOR = 0.01
_CACHE: dict = {}


def _memo(key, make, limit=64):
    if key not in _CACHE:
        if len(_CACHE) >= limit:
            _CACHE.pop(next(iter(_CACHE)))
        _CACHE[key] = make()
    return _CACHE[key]


def _clean(graph, candidates):
    names = set(candidates)
    result: dict = {}
    for caller, callees in graph.items():
        if caller not in names:
            continue
        for callee, weight in callees.items():
            if callee in names and callee != caller:
                result.setdefault(caller, {})[callee] = weight
    return result


def _observed(view):
    return _memo((view.dataset, view.cid, view.shift, "trace"), lambda: graphs.trace_graph(view))


def _base(view, family):
    def make():
        return signals.metric_scores(view) if family == "metric" else signals.log_scores(view)
    return _memo((view.dataset, view.cid, view.shift, "base", family), make)


def _corr(view):
    """|Pearson| matrix over metric columns of candidates in [-300, 180), plus column indexes."""
    def make():
        frame = view.metrics(view.pre[0], view.post[1])
        names = set(view.candidates)
        cols = [c for c in frame.columns if c != "t" and signals.split_metric(c)[0] in names]
        if not cols:
            return None
        x = frame[cols].to_numpy(dtype=float, na_value=np.nan)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            median = np.nanmedian(x, axis=0)
        x = np.where(np.isfinite(x), x, np.where(np.isfinite(median), median, 0.0)[None, :])
        x = x - x.mean(axis=0)
        sd = x.std(axis=0)
        ok = sd > 1e-12
        z = np.where(ok[None, :], x / np.where(ok, sd, 1.0)[None, :], 0.0)
        c = np.abs(z.T @ z) / len(z)
        by_service: dict = {}
        latency = {}
        for i, col in enumerate(cols):
            service, kind = signals.split_metric(col)
            by_service.setdefault(service, []).append(i)
            if kind == "latency-90":
                latency[service] = i
        return c, {s: np.array(v) for s, v in by_service.items()}, latency
    return _memo((view.dataset, view.cid, view.shift, "corr"), make)


def _sources(ctx):
    """name -> function(view) -> cleaned graph or None when there is no evidence."""
    static = graphs.static_graph(ctx.system)
    sources = {}
    if ctx.has_traces:
        sources["trace"] = lambda v: _clean(_observed(v), v.candidates) if v.has_traces else None
        for seed in SEEDS:
            sources[f"rl{seed}"] = (lambda s: lambda v: _clean(
                graphs.relabel(_observed(v), v.candidates, s), v.candidates) if v.has_traces else None)(seed)
    if static is not None:
        sources["static"] = lambda v: _clean(static, v.candidates)
    return sources


def _adjacency(graph, names, view=None, corr=False):
    index = {n: i for i, n in enumerate(names)}
    a = np.zeros((len(names), len(names)))
    info = _corr(view) if corr else None
    for caller, callees in graph.items():
        for callee in callees:
            weight = 1.0
            if info is not None:
                c, by_service, latency = info
                if caller in latency and callee in by_service:
                    weight = max(WEIGHT_FLOOR, float(c[latency[caller], by_service[callee]].max()))
            a[index[caller], index[callee]] = weight
    return a


def ppr(a, personalization, restart):
    """Stationary vector of the walk with restart; dangling rows restart to the personalization."""
    rows = a.sum(axis=1)
    live = rows > 0
    t = np.divide(a, rows[:, None], out=np.zeros_like(a), where=live[:, None])
    dangling = ~live
    pi = personalization.copy()
    for _ in range(2000):
        new = restart * personalization + (1 - restart) * (t.T @ pi + pi[dangling].sum() * personalization)
        done = np.abs(new - pi).sum() < 1e-12
        pi = new
        if done:
            break
    return pi


def _variant(family, source, direction, restart, corr, sources):
    def run(view):
        base = _base(view, family)
        names = list(view.candidates)
        values = np.array([base.get(n, 0.0) for n in names], dtype=float)
        values = np.where(np.isfinite(values) & (values > 0), values, 0.0)
        if values.sum() <= 0:
            return {}
        graph = {}
        if source != "none":
            graph = sources[source](view)
            if graph is None:
                return {}
        a = _adjacency(graph, names, view, corr)
        if direction == "rev":
            a = a.T
        pi = ppr(a, values / values.sum(), restart)
        return dict(zip(names, pi.tolist()))
    return run


def build(ctx):
    sources = _sources(ctx)
    variants = {"metric_max_z": lambda v: signals.metric_scores(v)}
    families = ["metric"] + (["log"] if ctx.has_logs else [])
    if ctx.has_logs:
        variants["log_max_z"] = lambda v: signals.log_scores(v)
    for family in families:
        for rname, restart in RESTARTS.items():
            variants[f"ppr_{family}_none_{rname}"] = _variant(family, "none", "fwd", restart, False, sources)
            for source in sources:
                for direction in ("fwd", "rev"):
                    variants[f"ppr_{family}_{source}_{direction}_{rname}"] = _variant(
                        family, source, direction, restart, False, sources)
            for source in ("trace", "static"):
                if source in sources:
                    variants[f"ppr_{family}_{source}corr_fwd_{rname}"] = _variant(
                        family, source, "fwd", restart, True, sources)
    return variants
