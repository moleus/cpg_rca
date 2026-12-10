"""E19 Causal discovery: can a graph learned from metrics replace the dependency graph?

Question
    (A) Does a graph learned only from metric time series agree with the call graph seen in
    traces, and by how much more than a random graph with the same number of edges?
    (B) Does a root-cause rule that uses a learned graph beat the same rule with the true
    (trace) graph, a wrong graph, or no graph?

Hypothesis
    Metrics of coupled services move together, so lagged correlation, Granger tests and partial
    correlation find some call edges above chance, but weakly: shared load (every service sees
    the same user traffic) creates many non-call edges, and 5 s bins hide short lags. A learned
    graph is expected to be worse than the trace graph and no better than no graph in ranking.

Learning (per case; one KPI series per service on 5 s bins of the pre window [-600,0), clipped to
the stored range; the KPI is latency-90, else workload, else cpu, the first one that has >= 80%
finite bins and a non-zero variance; gaps are interpolated; each series is standardized)
    G1  lagged cross-correlation: edge a->b ("a depends on b", b moves first) when
        max over lag 1..3 bins of corr(b(t-lag), a(t)) > 0.3 and it exceeds the same value of the
        reverse pair (b->a). The correlation is the signed Pearson correlation.
    G2  pairwise Granger-style F-test, 2 lags: a(t) on a(t-1), a(t-2) vs the same plus b(t-1),
        b(t-2), numpy least squares; edge a->b when p < 0.01 / (number of ordered pairs)
        (Bonferroni). When there are more than 30 services (Train Ticket) only the 30 with the
        highest squared coefficient of variation of the raw bins are tested (the squared
        coefficient of variation is an assumption: raw variance is not comparable across kinds
        such as seconds and fractions). Other services have no G2 edges.
    G3  undirected partial-correlation skeleton: precision matrix of corr + 0.1*I; edge when
        |partial correlation| >= 0.2.
    The KPI kinds differ between services (some have latency, some only cpu). This mixing is a
    limit of the design. Services without a usable series are not in the learned graph.

Part A (custom): agreement with the pre-window trace graph (graphs.trace_graph, window [-300,0))
    on fault windows of all cases, by graphs.edge_agreement: directed edges for G1 and G2,
    undirected edges for G3 (both graphs symmetrized; precision/recall are the same as for the
    undirected pair sets). Also reported: the undirected agreement of G1 and G2, and the static
    graph vs the trace graph (graphs.static_graph; reported as unavailable when there is none).
    Chance level: the exact expectation for a random graph with the same number of edges drawn
    uniformly from the ordered (or unordered) pairs of the services that the method could test;
    chance recall counts all observed trace edges in the denominator. No labels are used. Part A
    stops after 600 s and reports the number of cases done.

Part B (build): rule score_i = max(z_i - max(z_j for callees j of i, default 0), 0), where z is
    the signals.metric_scores robust z ("the anomaly of i is not explained by a callee").
    Variants
    metric_max_z            baseline (no graph)
    rule_trace              trace graph [-300,0)
    rule_static             static graph (only when graphs.static_graph exists)
    rule_g1 / rule_g2       learned graphs on [-600,0)
    rule_g3_undirected      every G3 neighbour counts as a callee
    rule_g1_fault           G1 learned on the fault window [-300,180) (uses post-boundary data)
    rule_trace_relabel_s1..s3   CONTROL: trace graph with relabelled services (seeds 1, 2, 3)
    rule_trace_reversed     CONTROL: trace graph with reversed edges (callers instead of callees)
    The no-graph variant is the baseline; relabel and reversed variants must fail if the graph
    content matters.

Support / refutation
    Support for learned graphs: Part A precision well above chance (lift > 2) AND rule_g1/rule_g2
    close to rule_trace in Top-1 and above the relabel controls. Refutation: lift near 1 or
    rule_g1/rule_g2 not above relabel controls / baseline. If rule_trace itself does not beat the
    baseline, the rule, not the graph, is the weak part and Part B cannot separate the graphs.
"""
from __future__ import annotations

import time
import zlib

import numpy as np
import pandas as pd
from scipy import stats

from research.lab import core, graphs, signals

META = {"id": "e19", "title": "Causal discovery from metrics vs the call graph",
        "datasets": ["RE2-OB", "RE3-OB", "RE2-TT", "RE3-TT"],
        "baseline": "metric_max_z"}

BIN = 5.0
KPI_ORDER = ("latency-90", "workload", "cpu")
LEARN = (-600.0, 0.0)
FAULT_LEARN = (-300.0, 180.0)
G1_THRESHOLD, G1_LAGS = 0.3, (1, 2, 3)
G2_ALPHA, G2_LAGS, G2_MAX_NODES = 0.01, 2, 30
G3_RIDGE, G3_THRESHOLD = 0.1, 0.2
STORED = (-720.0, 420.0)
PART_A_SECONDS = 600
RELABEL_SEEDS = (1, 2, 3)

_SERIES: dict = {"cid": None, "data": {}}
_LEARNED: dict = {}
_TRACE: dict = {}
_SCORES: dict = {"key": None, "value": None}


def _series(view, lo: float, hi: float):
    """(names, X standardized bins x services, cv2) for the KPI series of the window [lo, hi)."""
    if _SERIES["cid"] != view.cid:
        _SERIES["cid"], _SERIES["data"] = view.cid, {}
    key = (view.shift, lo, hi)
    if key in _SERIES["data"]:
        return _SERIES["data"][key]
    lo_eff, hi_eff = max(lo, STORED[0] - view.shift), min(hi, STORED[1] - view.shift)
    result = ([], np.zeros((0, 0)), np.zeros(0))
    n_bins = int((hi_eff - lo_eff) // BIN)
    frame = view.metrics(lo_eff, hi_eff)
    if n_bins >= 24 and len(frame):
        wanted = {}
        for service in view.candidates:
            wanted[service] = [f"{service}_{k}" for k in KPI_ORDER if f"{service}_{k}" in frame.columns]
        columns = sorted({c for cols in wanted.values() for c in cols})
        if columns:
            index = ((frame.t.to_numpy(float) - lo_eff) // BIN).astype(int)
            binned = frame[columns].groupby(index).mean().reindex(range(n_bins))
            names, series, cv2 = [], [], []
            for service in view.candidates:
                for column in wanted[service]:
                    values = binned[column].to_numpy(float)
                    finite = np.isfinite(values)
                    if finite.mean() < 0.8 or np.nanstd(values) < 1e-12:
                        continue
                    if not finite.all():
                        values = np.interp(np.arange(n_bins), np.flatnonzero(finite), values[finite])
                    mean, std = float(values.mean()), float(values.std())
                    names.append(service)
                    cv2.append(std ** 2 / max(mean ** 2, 1e-12))
                    series.append((values - mean) / std)
                    break
            if series:
                result = (names, np.column_stack(series), np.array(cv2))
    _SERIES["data"][key] = result
    return result


def learn_g1(X: np.ndarray, names: list) -> dict:
    n = len(names)
    best = np.full((n, n), -np.inf)
    for lag in G1_LAGS:
        earlier, later = X[:-lag], X[lag:]
        ze = (earlier - earlier.mean(0)) / (earlier.std(0) + 1e-12)
        zl = (later - later.mean(0)) / (later.std(0) + 1e-12)
        correlation = ze.T @ zl / len(earlier)        # [b, a] = corr(b(t-lag), a(t))
        best = np.maximum(best, correlation.T)        # [a, b]
    np.fill_diagonal(best, -np.inf)
    keep = (best > G1_THRESHOLD) & (best > best.T)
    return _to_graph(keep, names, best)


def learn_g2(X: np.ndarray, names: list) -> dict:
    T, n = X.shape
    m = T - G2_LAGS
    if m < 20 or n < 2:
        return {}
    target = X[G2_LAGS:]
    lagged = [X[G2_LAGS - k:T - k] for k in range(1, G2_LAGS + 1)]   # each m x n
    ones = np.ones(m)
    dof = m - (1 + 2 * G2_LAGS)
    cutoff = G2_ALPHA / (n * (n - 1))
    keep = np.zeros((n, n), dtype=bool)
    for a in range(n):
        y = target[:, a]
        own = np.column_stack([ones] + [lag[:, a] for lag in lagged])
        beta = np.linalg.lstsq(own, y, rcond=None)[0]
        rss_r = float(np.sum((y - own @ beta) ** 2))
        # full models for all causes b at once: design m x (1 + 2 + 2) per b
        design = np.empty((n, m, own.shape[1] + G2_LAGS))
        design[:, :, :own.shape[1]] = own[None, :, :]
        for k, lag in enumerate(lagged):
            design[:, :, own.shape[1] + k] = lag.T
        gram = np.einsum("bmi,bmj->bij", design, design) + 1e-9 * np.eye(design.shape[2])[None]
        rhs = np.einsum("bmi,m->bi", design, y)
        coef = np.linalg.solve(gram, rhs[..., None])[..., 0]
        rss_f = np.sum((y[None, :] - np.einsum("bmi,bi->bm", design, coef)) ** 2, axis=1)
        f_value = ((rss_r - rss_f) / G2_LAGS) / np.maximum(rss_f / dof, 1e-12)
        p_value = stats.f.sf(f_value, G2_LAGS, dof)
        p_value[a] = 1.0
        keep[a] = p_value < cutoff
    return _to_graph(keep, names, None)


def learn_g3(X: np.ndarray, names: list) -> dict:
    corr = np.corrcoef(X.T)
    precision = np.linalg.inv(corr + G3_RIDGE * np.eye(len(names)))
    scale = np.sqrt(np.diag(precision))
    partial = -precision / np.outer(scale, scale)
    np.fill_diagonal(partial, 0.0)
    keep = np.abs(partial) >= G3_THRESHOLD
    return _to_graph(keep, names, partial)


def _to_graph(keep: np.ndarray, names: list, weights) -> dict:
    graph: dict = {}
    for a, b in zip(*np.nonzero(keep)):
        if names[a] != names[b]:
            graph.setdefault(names[a], {})[names[b]] = 1.0 if weights is None else float(weights[a, b])
    return graph


def learned(view, method: str, window=LEARN):
    """(graph, tested nodes). Cached per case window and method."""
    key = (view.cid, view.shift, method, window)
    if key not in _LEARNED:
        names, X, cv2 = _series(view, *window)
        nodes, graph = list(names), {}
        if len(names) >= 3:
            if method == "g1":
                graph = learn_g1(X, names)
            elif method == "g2":
                order = np.arange(len(names))
                if len(names) > G2_MAX_NODES:
                    order = np.sort(np.argsort(-cv2, kind="stable")[:G2_MAX_NODES])
                nodes = [names[i] for i in order]
                graph = learn_g2(X[:, order], nodes)
            elif method == "g3":
                graph = learn_g3(X, names)
        _LEARNED[key] = (graph, nodes)
    return _LEARNED[key]


def trace_graph(view) -> dict:
    key = (view.cid, view.shift)
    if key not in _TRACE:
        _TRACE[key] = graphs.trace_graph(view)
    return _TRACE[key]


def _z(view) -> dict:
    key = (view.cid, view.shift)
    if _SCORES["key"] != key:
        _SCORES["key"], _SCORES["value"] = key, signals.metric_scores(view)
    return _SCORES["value"]


def graph_rule(view, graph: dict) -> dict:
    """score_i = max(z_i - max(z_j for callees j of i, default 0), 0)."""
    z = _z(view)
    result = {}
    for service, value in z.items():
        if not np.isfinite(value):
            continue
        explained = max((z.get(callee, 0.0) for callee in graph.get(service, {}) if np.isfinite(z.get(callee, 0.0))),
                        default=0.0)
        result[service] = max(value - explained, 0.0)
    return result


def _symmetrize(graph: dict) -> dict:
    result: dict = {}
    for a, callees in graph.items():
        for b in callees:
            result.setdefault(a, {})[b] = 1
            result.setdefault(b, {})[a] = 1
    return result


def build(ctx):
    variants = {"metric_max_z": lambda v: _z(v)}
    if ctx.has_traces:
        variants["rule_trace"] = lambda v: graph_rule(v, trace_graph(v))
        for seed in RELABEL_SEEDS:
            variants[f"rule_trace_relabel_s{seed}"] = (
                lambda v, s=seed: graph_rule(v, graphs.relabel(trace_graph(v), v.candidates, s)))
        variants["rule_trace_reversed"] = lambda v: graph_rule(v, graphs.reverse(trace_graph(v)))
    static = graphs.static_graph(ctx.system)
    if static is not None:
        variants["rule_static"] = lambda v: graph_rule(v, static)
    variants["rule_g1"] = lambda v: graph_rule(v, learned(v, "g1")[0])
    variants["rule_g2"] = lambda v: graph_rule(v, learned(v, "g2")[0])
    variants["rule_g3_undirected"] = lambda v: graph_rule(v, learned(v, "g3")[0])
    variants["rule_g1_fault"] = lambda v: graph_rule(v, learned(v, "g1", FAULT_LEARN)[0])
    return variants


def _chance(n_nodes: int, n_edges: int, observed_in: int, observed_total: int, directed: bool) -> dict:
    universe = n_nodes * (n_nodes - 1) if directed else n_nodes * (n_nodes - 1) // 2
    if universe <= 0 or observed_total <= 0:
        return {"precision": None, "recall": None}
    precision = observed_in / universe
    return {"precision": precision, "recall": n_edges * precision / observed_total}


def _agreement(predicted: dict, nodes: list, observed: dict, directed: bool) -> dict:
    if not directed:
        predicted, observed = _symmetrize(predicted), _symmetrize(observed)
    stats_ = graphs.edge_agreement(predicted, observed)
    members = set(nodes)
    pairs = {(u, v) for u, vs in observed.items() for v in vs}
    inside = {(u, v) for u, v in pairs if u in members and v in members}
    if directed:
        n_pred, n_in, n_obs = stats_["predicted"], len(inside), len(pairs)
    else:
        n_pred, n_in, n_obs = stats_["predicted"] // 2, len(inside) // 2, len(pairs) // 2
    chance = _chance(len(nodes), n_pred, n_in, n_obs, directed)
    return {"edges": n_pred, "observed": n_obs, "precision": stats_["precision"], "recall": stats_["recall"],
            "chance_precision": chance["precision"], "chance_recall": chance["recall"]}


def _mean(rows: list, key: str):
    values = [r[key] for r in rows if r.get(key) is not None]
    return float(np.mean(values)) if values else None


def _report(rows: list) -> dict:
    out = {"cases": len(rows), "mean_edges": _mean(rows, "edges"), "mean_trace_edges": _mean(rows, "observed"),
           "precision": _mean(rows, "precision"), "recall": _mean(rows, "recall"),
           "chance_precision": _mean(rows, "chance_precision"), "chance_recall": _mean(rows, "chance_recall")}
    if out["precision"] is not None and out["chance_precision"]:
        out["precision_lift_over_chance"] = out["precision"] / out["chance_precision"]
    if out["recall"] is not None and out["chance_recall"]:
        out["recall_lift_over_chance"] = out["recall"] / out["chance_recall"]
    return out


def custom(ctx):
    started = time.time()
    index, views = core.open_dataset(ctx)
    rows = {"g1_directed": [], "g2_directed": [], "g3_undirected": [], "g1_undirected": [], "g2_undirected": [],
            "static_directed": [], "static_undirected": []}
    static = graphs.static_graph(ctx.system)
    done = 0
    for view in views():
        if time.time() - started > PART_A_SECONDS:
            break
        observed = trace_graph(view)
        if observed:
            g1, n1 = learned(view, "g1")
            g2, n2 = learned(view, "g2")
            g3, n3 = learned(view, "g3")
            rows["g1_directed"].append(_agreement(g1, n1, observed, True))
            rows["g2_directed"].append(_agreement(g2, n2, observed, True))
            rows["g3_undirected"].append(_agreement(g3, n3, observed, False))
            rows["g1_undirected"].append(_agreement(g1, n1, observed, False))
            rows["g2_undirected"].append(_agreement(g2, n2, observed, False))
            if static is not None:
                nodes = list(view.candidates)
                rows["static_directed"].append(_agreement(static, nodes, observed, True))
                rows["static_undirected"].append(_agreement(static, nodes, observed, False))
        view.release()
        done += 1
    result = {"cases_done": done, "cases_total": len(index["cases"]), "seconds": round(time.time() - started, 1),
              "trace_graph": "graphs.trace_graph, window [-300,0), fault windows only",
              "learning_window": list(LEARN),
              "labels_used": False,
              "static_graph_available": static is not None,
              "chance": "exact expectation for a random graph with the same edge count over the tested node pairs"}
    for name, items in rows.items():
        if items:
            result[name] = _report(items)
    return result
