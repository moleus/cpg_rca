"""E11 Workload-normalized volume: remove the traffic nuisance with the dependency graph.

Question
    A change in user traffic moves the log volume (and the workload metric) of every
    service. A service that is called by others should follow the traffic of its callers.
    If we predict each service's volume from the volume of its callers over the
    dependency graph and score only the residual, do we remove this nuisance and expose
    the service whose volume moved for another reason?

Hypothesis
    The faulty service breaks the proportionality between its volume and its callers'
    volume. Graph-normalized residuals rank it better than raw volume change, and wrong
    (relabelled) graphs or a global traffic proxy rank it worse than the true graph.

Series (10-second bins over [-300, 180): 30 pre bins, 18 post bins)
    log volume   : log line count of the service per bin (0 when the service is silent)
    workload     : mean of the `<service>_workload` metric per bin (services with that
                   metric only; other services are absent from the workload variants)

Residual score (same code for every variant)
    pred_s(bin) = r * upstream_s(bin), r = median over pre bins of volume_s / (upstream_s + 1)
    res(bin)    = volume_s - pred_s
    score       = |median of res over post bins| / max(robust sigma of pre res, floor)
    floor       = max(0.1 * |median pre volume|, absolute floor); absolute floor is 1 line
                  for log counts and 1% of the median pre level over services for workload.
    upstream_s  = sum of the same series over the callers of s (graph edge caller -> s).
                  A service with no caller in the graph (the entry service) uses the global
                  proxy below. Callers outside the candidate set are ignored.
    Global proxy: the volume of the entry service of the pre-window trace graph (a node
                  with no caller and the largest outgoing weight; if there is no trace graph,
                  the candidate with the largest pre volume). For the entry service itself
                  the proxy is the sum over all other services.
    raw          : pred is the constant median of the pre bins (no normalization).

Variants
    log_template_z          baseline: signals.log_scores(view)
    metric_max_z            reference
    raw_log, raw_workload                     no normalization
    norm_trace_log, norm_trace_workload       upstream over the pre-window trace graph
    norm_static_log, norm_static_workload     upstream over the code-derived static graph
                                              (when graphs/ has one for the system)
    norm_global_log, norm_global_workload     upstream = global traffic proxy (no graph)
    rel_trace_log_s{1,2,3}, rel_trace_workload_s{1,2,3}   NEGATIVE CONTROL: trace graph with
                                              permuted service identities (graphs.relabel)
    rel_static_log_s{1,2,3}                   NEGATIVE CONTROL for the static graph
    rrf_template_normtrace, rrf_template_normstatic   rrf(log_template_z, normalized log residual)
    template_share_z        composition instead of volume: for each service take its 30
                            templates with the highest pre count, use the share of the
                            service's own log volume in the window, two-proportion z of the
                            share change (pre [-300,0) vs post [0,180)); score = max |z|
    template_rate_top30     same 30 templates, plain Poisson rate z (not volume-normalized);
                            the matched baseline of template_share_z

Support / refutation
    Support: norm_trace_* or norm_static_* beat raw_* and the global proxy with a paired
    delta CI above 0, the relabel controls fall to or below raw_*, and template_share_z
    beats template_rate_top30. Refutation: relabel controls equal the true graph (the gain
    is a generic scale effect of the ratio, not the graph), or no normalized variant beats
    raw volume change.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from research.lab import graphs, signals

META = {"id": "e11", "title": "Workload-normalized volume residuals over the dependency graph",
        "datasets": ["RE2-OB", "RE3-OB", "RE2-TT", "RE3-TT"],
        "baseline": "log_template_z"}

BIN = 10.0
LO, HI = -300.0, 180.0
N_PRE = 30
N_BINS = 48
SEEDS = (1, 2, 3)
TOP_TEMPLATES = 30


def _log_volume(view) -> pd.DataFrame:
    """Rows: 48 bins, columns: candidate services, log counts."""
    logs = view.logs(LO, HI)
    frame = pd.DataFrame(0.0, index=range(N_BINS), columns=view.candidates)
    if logs.empty:
        return frame
    bins = ((logs.t.to_numpy(float) - LO) // BIN).astype(int)
    counts = pd.crosstab(bins, logs.service.to_numpy())
    for service in counts.columns:
        if service in frame.columns:
            frame[service] = counts[service].reindex(range(N_BINS), fill_value=0).to_numpy(float)
    return frame


def _workload(view) -> pd.DataFrame:
    """Mean `<service>_workload` per bin; only services that have the metric."""
    frame = view.metrics(LO, HI)
    columns = {c[:-len("_workload")]: c for c in frame.columns
               if c.endswith("_workload") and c[:-len("_workload")] in view.candidates}
    if frame.empty or not columns:
        return pd.DataFrame(index=range(N_BINS))
    bins = ((frame.t.to_numpy(float) - LO) // BIN).astype(int)
    grouped = frame[list(columns.values())].apply(pd.to_numeric, errors="coerce").groupby(bins).mean()
    grouped = grouped.reindex(range(N_BINS)).interpolate(limit_direction="both")
    grouped.columns = list(columns)
    return grouped.fillna(0.0)


def _callers(graph: dict) -> dict:
    result: dict = {}
    for caller, callees in graph.items():
        for callee in callees:
            if caller != callee:
                result.setdefault(callee, set()).add(caller)
    return result


def _entry(graph: dict, volume: pd.DataFrame):
    callers = _callers(graph)
    roots = [n for n in graphs.nodes_of(graph) if n not in callers and n in volume.columns]
    if roots:
        weight = {n: sum(graph.get(n, {}).values()) for n in roots}
        return sorted(roots, key=lambda n: (-weight[n], n))[0]
    return volume.iloc[:N_PRE].sum().sort_values(ascending=False, kind="stable").index[0]


def _score(series: np.ndarray, upstream: np.ndarray | None, abs_floor: float) -> float:
    pre, post = series[:N_PRE], series[N_PRE:]
    level = float(np.median(pre))
    if upstream is None:
        res = series - level
    else:
        ratio = float(np.median(pre / (upstream[:N_PRE] + 1.0)))
        res = series - ratio * upstream
    sigma = signals.robust_sigma(res[:N_PRE])
    floor = max(0.1 * abs(level), abs_floor)
    return float(abs(np.median(res[N_PRE:])) / max(sigma, floor))


def _scores(volume: pd.DataFrame, graph: dict | None, entry: str | None, abs_floor: float) -> dict:
    """graph None: raw. graph is a dict: caller graph. entry given with graph == {}: global proxy."""
    if volume.shape[1] == 0:
        return {}
    values = volume.to_numpy(float)
    index = {name: i for i, name in enumerate(volume.columns)}
    total = values.sum(axis=1)
    result = {}
    callers = _callers(graph) if graph else {}
    for service, i in index.items():
        if graph is None:
            upstream = None
        else:
            sources = [index[c] for c in sorted(callers.get(service, ())) if c in index and c != service]
            if graph and sources:
                upstream = values[:, sources].sum(axis=1)
            elif entry is not None and entry != service and entry in index:
                upstream = values[:, index[entry]]
            else:
                upstream = total - values[:, i]
        result[service] = _score(values[:, i], upstream, abs_floor)
    return result


def _share_scores(view) -> tuple[dict, dict]:
    table = signals.log_counts(view)
    if table.empty:
        return {}, {}
    share, rate = {}, {}
    for service, group in table.groupby("service"):
        n0, n1 = float(group.c_pre.sum()), float(group.c_post.sum())
        if n0 <= 0 or n1 <= 0:
            continue
        top = group.sort_values(["c_pre", "key"], ascending=[False, True], kind="stable").head(TOP_TEMPLATES)
        c0, c1 = top.c_pre.to_numpy(float), top.c_post.to_numpy(float)
        pooled = (c0 + c1) / (n0 + n1)
        se = np.sqrt(np.maximum(pooled * (1 - pooled), 1e-4) * (1 / n0 + 1 / n1))
        share[service] = float(np.max(np.abs(c1 / n1 - c0 / n0) / se))
        rate[service] = float(np.max(np.abs(signals.poisson_z(c0, c1, 300.0, 180.0))))
    return share, rate


def build(ctx):
    static = graphs.static_graph(ctx.system) if ctx.system in ("ob", "tt") else None
    ctx.notes["static_graph"] = ({"edges": sum(len(v) for v in static.values())} if static
                                 else "none for this system")
    stats = {"trace_graph_cases": 0, "trace_graph_empty": 0, "trace_edges_total": 0}
    ctx.notes["trace_graph_stats"] = stats
    cache: dict = {}

    def case(view) -> dict:
        key = (view.cid, view.shift)
        if key not in cache:
            if len(cache) > 4:
                cache.clear()
            data = {"log": _log_volume(view)}
            if ctx.has_logs and view.has_traces:
                trace = graphs.trace_graph(view)
            else:
                trace = {}
            data["trace"] = trace
            stats["trace_graph_cases"] += 1
            stats["trace_graph_empty"] += int(not trace)
            stats["trace_edges_total"] += sum(len(v) for v in trace.values())
            data["wl"] = _workload(view)
            data["entry"] = _entry(trace, data["log"])
            data["entry_static"] = _entry(static, data["log"]) if static else data["entry"]
            floor = 0.0
            if data["wl"].shape[1]:
                floor = 0.01 * float(np.median(np.abs(np.median(data["wl"].iloc[:N_PRE].to_numpy(float), axis=0)))) + 1e-9
            data["wl_floor"] = floor
            cache[key] = data
        return cache[key]

    def variant(quantity: str, source: str, seed: int | None = None):
        def run(view):
            data = case(view)
            volume = data["log"] if quantity == "log" else data["wl"]
            floor = 1.0 if quantity == "log" else data["wl_floor"]
            if source == "raw":
                return _scores(volume, None, None, floor)
            if source == "global":
                return _scores(volume, {}, data["entry"], floor)
            graph = data["trace"] if source == "trace" else static
            entry = data["entry"] if source == "trace" else data["entry_static"]
            if seed is not None:
                graph = graphs.relabel(graph, view.candidates, seed)
                entry = _entry(graph, data["log"])
            if not graph:
                return {}
            return _scores(volume, graph, entry, floor)
        return run

    base_cache: dict = {}

    def base(view):
        key = (view.cid, view.shift)
        if key not in base_cache:
            if len(base_cache) > 4:
                base_cache.clear()
            base_cache[key] = signals.log_scores(view)
        return base_cache[key]

    def fused(source):
        inner = variant("log", source)
        return lambda view: signals.rrf([base(view), inner(view)], view.candidates)

    shares: dict = {}

    def share_pair(view):
        key = (view.cid, view.shift)
        if key not in shares:
            if len(shares) > 4:
                shares.clear()
            shares[key] = _share_scores(view)
        return shares[key]

    variants = {"log_template_z": base, "metric_max_z": lambda v: signals.metric_scores(v),
                "raw_log": variant("log", "raw"), "raw_workload": variant("wl", "raw"),
                "norm_global_log": variant("log", "global"), "norm_global_workload": variant("wl", "global")}
    if ctx.has_traces:
        variants["norm_trace_log"] = variant("log", "trace")
        variants["norm_trace_workload"] = variant("wl", "trace")
        variants["rrf_template_normtrace"] = fused("trace")
        for seed in SEEDS:
            variants[f"rel_trace_log_s{seed}"] = variant("log", "trace", seed)
            variants[f"rel_trace_workload_s{seed}"] = variant("wl", "trace", seed)
    if static:
        variants["norm_static_log"] = variant("log", "static")
        variants["norm_static_workload"] = variant("wl", "static")
        variants["rrf_template_normstatic"] = fused("static")
        for seed in SEEDS:
            variants[f"rel_static_log_s{seed}"] = variant("log", "static", seed)
    variants["template_share_z"] = lambda v: share_pair(v)[0]
    variants["template_rate_top30"] = lambda v: share_pair(v)[1]
    return variants
