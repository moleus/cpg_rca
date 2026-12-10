"""E02 Deepest anomalous service (explain-away on the dependency graph).

Question: does a dependency graph help when it is used to explain away
anomalies that a service only inherits from its dependencies?

Hypothesis: if service A calls B and both are anomalous, the anomaly of A may
be caused by B. The root is then the deepest anomalous service, the "frontier":
an anomalous service with no anomalous callee. Callers of the root are
anomalous because of the root, so they should be ranked below it.

Node anomaly: `signals.metric_scores` (max robust z) or `signals.log_scores`.
A service is anomalous when its score is >= a fixed threshold (3 or 6; the same
numbers are used for the log z).

Variants, for each family F in {metric, log}:
  fr_F_z{3,6}_S   hard frontier. score = base + bonus if the service is a frontier
                  member, where bonus = max(base) + 1, so frontier members come
                  first and keep the base order inside and outside the frontier.
  soft_F_S        score = max(0, z_i - max over callees j of z_j), the part of the
                  anomaly that no callee explains; tie-break: + 1e-9 * z_i / max(z)
                  so that the base order decides among equal residuals.
  S is the graph source:
    none          no graph (hard variant: every anomalous service is a frontier
                  member, so the order equals the base order; the soft variant
                  equals the base and is omitted)
    trace, static callee-based, graph from pre-window traces / from code
    trace_rev, static_rev
                  OPPOSITE CONTROL: the same rule with callers instead of callees
    rl1, rl2, rl3 NEGATIVE CONTROL: trace graph with permuted service identities
                  (seeds 1, 2, 3)
  metric_max_z, log_max_z   plain scores (baseline is metric_max_z)
Static variants exist only when graphdata has a graph for the system.

Services that are not in the graph have no callee (and no caller), so the hard
rule treats an anomalous one as a frontier member and the soft rule keeps its
base score. Services without a score are not returned.

Support: trace/static callee-based variants beat the baseline and the reversed
and relabel controls. Refutation: the reversed or relabel variants do as well
as the real graph, or no variant beats the baseline.
"""
import numpy as np

from research.lab import graphs, signals

META = {"id": "e02", "title": "Deepest anomalous service (frontier, explain-away)",
        "datasets": ["RE2-OB", "RE3-OB", "RE2-TT", "RE3-TT"], "baseline": "metric_max_z"}

SEEDS = (1, 2, 3)
THRESHOLDS = (3, 6)
TIE = 1e-9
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
    """name -> function(view) -> (graph or None, reversed?). Reversed swaps callees for callers."""
    static = graphs.static_graph(ctx.system)
    sources = {"none": lambda v: {}}
    if ctx.has_traces:
        sources["trace"] = lambda v: _clean(_observed(v), v.candidates) if v.has_traces else None
        sources["trace_rev"] = sources["trace"]
        for seed in SEEDS:
            sources[f"rl{seed}"] = (lambda s: lambda v: _clean(
                graphs.relabel(_observed(v), v.candidates, s), v.candidates) if v.has_traces else None)(seed)
    if static is not None:
        sources["static"] = lambda v: _clean(static, v.candidates)
        sources["static_rev"] = sources["static"]
    return sources


def _matrix(graph, names, reverse):
    """a[i, j] = 1 when j is a callee of i (or a caller of i when reverse)."""
    index = {n: i for i, n in enumerate(names)}
    a = np.zeros((len(names), len(names)))
    for caller, callees in graph.items():
        for callee in callees:
            a[index[caller], index[callee]] = 1.0
    return a.T if reverse else a


def _vector(view, family):
    base = _base(view, family)
    names = list(view.candidates)
    present = np.array([n in base and np.isfinite(base[n]) for n in names])
    z = np.array([base[n] if p else 0.0 for n, p in zip(names, present)], dtype=float)
    return names, present, z


def _hard(family, source, reverse, threshold, sources):
    def run(view):
        names, present, z = _vector(view, family)
        if not present.any():
            return {}
        graph = sources[source](view)
        if graph is None:
            return {}
        a = _matrix(graph, names, reverse)
        anomalous = present & (z >= threshold)
        explained = (a @ anomalous.astype(float)) > 0
        frontier = anomalous & ~explained
        bonus = float(z[present].max()) + 1.0
        score = z + bonus * frontier
        return {n: float(s) for n, s, p in zip(names, score, present) if p}
    return run


def _soft(family, source, reverse, sources):
    def run(view):
        names, present, z = _vector(view, family)
        if not present.any():
            return {}
        graph = sources[source](view)
        if graph is None:
            return {}
        a = _matrix(graph, names, reverse)
        other = np.where(a > 0, z[None, :], -np.inf).max(axis=1)
        other = np.where(np.isfinite(other), other, 0.0)
        top = float(z.max())
        score = np.maximum(z - other, 0.0) + (TIE * z / top if top > 0 else 0.0)
        return {n: float(s) for n, s, p in zip(names, score, present) if p}
    return run


def build(ctx):
    sources = _sources(ctx)
    variants = {"metric_max_z": lambda v: signals.metric_scores(v)}
    families = ["metric"] + (["log"] if ctx.has_logs else [])
    if ctx.has_logs:
        variants["log_max_z"] = lambda v: signals.log_scores(v)
    for family in families:
        for source in sources:
            reverse = source.endswith("_rev")
            for threshold in THRESHOLDS:
                variants[f"fr_{family}_z{threshold}_{source}"] = _hard(family, source, reverse, threshold, sources)
            if source != "none":
                variants[f"soft_{family}_{source}"] = _soft(family, source, reverse, sources)
    return variants
