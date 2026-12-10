"""E03 Graph signal residual: high-pass versus low-pass filtering of anomaly.

Question: when the anomaly of each service is treated as a signal on the
dependency graph, does the residual after removing the neighbor average rank
the root better than the raw signal? Or does smoothing help?

Hypotheses.
  High-pass (explain-away): the root stands out from its neighbors, because the
  neighbors show a weaker, inherited anomaly. x - alpha * mean(neighbors) lowers
  the services that are surrounded by anomalous neighbors.
  Low-pass (the opposite): faults spread, so a service whose neighborhood is
  anomalous is more likely to be the root. x + alpha * mean(neighbors).

Signal x: rank-normalized node anomaly over the candidates, in (0, 1] with 0
for services without a score (`signals.rank_normalize`). Node anomaly is the
plain metric score (`signals.metric_scores`) or the log score
(`signals.log_scores`). Neighbor mean = row-normalized adjacency times x; a
service without neighbors in the chosen set has neighbor mean 0, so it keeps its
own x (services that are not in the graph keep their base signal).

Variants, for each family F in {metric, log} and each graph source S:
  lap_F_S_und_hp05 / und_hp10   undirected, high-pass, alpha 0.5 / 1.0
  lap_F_S_und_lp05 / und_lp10   undirected, low-pass, alpha 0.5 / 1.0
  lap_F_S_out_hp05 / out_hp10   callees only (the service depends on them)
  lap_F_S_in_hp05 / in_hp10     callers only
  lap_F_S_out_lp10 / in_lp10    directed low-pass (trace and static only)
  lap_F_nograph                 rank-normalized x only (no graph, sanity)
  S: trace (pre-window traces), static (code; only when graphdata has it),
     rl1, rl2, rl3 = NEGATIVE CONTROL: trace graph with permuted service identities
  metric_max_z, log_max_z       plain scores (baseline is metric_max_z)

Support: high-pass (or low-pass) variants on the real graphs beat the baseline,
and the relabel controls do not. Refutation: the relabel controls do as well as
the real graphs, or no variant beats the baseline. If low-pass wins and
high-pass loses, the "explain-away" idea is wrong for this data.
"""
import numpy as np

from research.lab import graphs, signals

META = {"id": "e03", "title": "Graph signal residual (high-pass and low-pass)",
        "datasets": ["RE2-OB", "RE3-OB", "RE2-TT", "RE3-TT"], "baseline": "metric_max_z"}

SEEDS = (1, 2, 3)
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


def _sources(ctx):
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


def _adjacency(view, source, sources):
    """Binary caller -> callee matrix over view.candidates, or None without evidence."""
    def make():
        graph = sources[source](view)
        if graph is None:
            return None
        names = list(view.candidates)
        index = {n: i for i, n in enumerate(names)}
        a = np.zeros((len(names), len(names)))
        for caller, callees in graph.items():
            for callee in callees:
                a[index[caller], index[callee]] = 1.0
        return a
    return _memo((view.dataset, view.cid, view.shift, "adj", source), make)


def _filtered(family, source, mode, alpha, sources):
    def run(view):
        base = _base(view, family)
        names = list(view.candidates)
        if not any(n in base for n in names):
            return {}
        x = signals.rank_normalize(base, names)
        x = np.array([x[n] for n in names])
        if not x.any():
            return {}
        if source == "none":
            return dict(zip(names, x.tolist()))
        a = _adjacency(view, source, sources)
        if a is None:
            return {}
        s = {"und": (a + a.T) > 0, "out": a > 0, "in": a.T > 0}[mode[:-3]].astype(float)
        degree = s.sum(axis=1)
        neighbor = np.divide(s @ x, degree, out=np.zeros_like(x), where=degree > 0)
        sign = -1.0 if mode.endswith("hp") else 1.0
        return dict(zip(names, (x + sign * alpha * neighbor).tolist()))
    return run


def build(ctx):
    sources = _sources(ctx)
    variants = {"metric_max_z": lambda v: signals.metric_scores(v)}
    families = ["metric"] + (["log"] if ctx.has_logs else [])
    if ctx.has_logs:
        variants["log_max_z"] = lambda v: signals.log_scores(v)
    for family in families:
        variants[f"lap_{family}_nograph"] = _filtered(family, "none", "und_hp", 0.0, sources)
        for source in sources:
            plan = [("und_hp", "05", 0.5), ("und_hp", "10", 1.0), ("und_lp", "05", 0.5), ("und_lp", "10", 1.0),
                    ("out_hp", "05", 0.5), ("out_hp", "10", 1.0), ("in_hp", "05", 0.5), ("in_hp", "10", 1.0)]
            if source in ("trace", "static"):
                plan += [("out_lp", "10", 1.0), ("in_lp", "10", 1.0)]
            for mode, tag, alpha in plan:
                kind = mode.split("_")
                variants[f"lap_{family}_{source}_{kind[0]}_{kind[1]}{tag}"] = _filtered(
                    family, source, mode, alpha, sources)
    return variants
