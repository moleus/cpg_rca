"""E24 (deep dive): regression-based intervention recognition on the code graph.

Idea (after CIRCA, Li et al., KDD 2022). A fault is an intervention on one
service. In a structural model each propagating KPI of a service is a function
of the same KPI of the services it calls. Fit that function on healthy data.
After the boundary, the faulty service is the one whose KPI no longer follows
its callees: its regression residual moves, while a victim's KPI is still
explained by its callees. The parents come from the code-derived graph, so no
trace is needed.

Per service s and kind k in {latency-50, latency-90, error, workload}:
    y_s(t) = a + sum_{c in callees(s)} b_c * y_c(t) + e(t)      (ridge, pre window, 5 s bins)
    z_res(s,k) = |median post residual - median pre residual| / robust sigma(pre residual)
A service without callees keeps its plain z. Local kinds (cpu, mem, diskio,
socket) are not regressed. score(s) = max(z_local(s), max_k z_res(s,k)).

Variants
  metric_max_z                 baseline
  reg_static, reg_trace        parents from the code graph / the pre-window trace graph
  reg_<g>_prop_only            without the local kinds (pure structural test)
  reg_<g>_rev                  parents = callers (wrong causal direction)
  reg_<g>_rl1..3               parents after identity permutation (wrong links)
  reg_global                   parent = the mean KPI of all other services (no graph)
Support: reg_static above the baseline and above reg_global and the controls.
"""
from __future__ import annotations

import numpy as np

from research.lab import graphs, signals

META = {"id": "e24", "title": "Intervention recognition by regression on the code graph",
        "datasets": ["RE1-OB", "RE1-TT", "RE2-OB", "RE2-TT", "RE3-OB", "RE3-TT"], "baseline": "metric_max_z"}

LOCAL = ["cpu", "mem", "diskio", "socket"]
PROP = ["latency-50", "latency-90", "error", "workload"]
BIN = 5.0
_cache: dict = {}


def prepared(view):
    key = (view.dataset, view.cid, view.shift)
    if key not in _cache:
        _cache.clear()
        table = signals.metric_table(view).dropna(subset=["z"])
        frame = view.metrics(view.pre[0], view.post[1])
        bins = np.floor(frame.t.to_numpy() / BIN).astype(int)
        binned = frame.drop(columns=["t"]).groupby(bins).mean()
        _cache[key] = {"table": table, "binned": binned, "is_pre": binned.index.to_numpy() < 0,
                       "all": table.groupby("service")["z"].max().to_dict(),
                       "local": table.loc[table.kind.isin(LOCAL)].groupby("service")["z"].max().to_dict(),
                       "plain": {(r.service, r.kind): r.z for r in table.itertuples()}}
    return _cache[key]


def residual_z(y: np.ndarray, x: np.ndarray, is_pre: np.ndarray, ridge: float = 1.0):
    ok = np.isfinite(y) & np.isfinite(x).all(axis=1)
    pre, post = ok & is_pre, ok & ~is_pre
    if pre.sum() < 20 or post.sum() < 5:
        return None
    mean, scale = x[pre].mean(axis=0), x[pre].std(axis=0)
    keep = scale > 1e-12
    if not keep.any():
        return None
    design = (x[:, keep] - mean[keep]) / scale[keep]
    center = y[pre].mean()
    gram = design[pre].T @ design[pre] + ridge * np.eye(design.shape[1])
    beta = np.linalg.solve(gram, design[pre].T @ (y[pre] - center))
    residual = y - center - design @ beta
    sigma = max(signals.robust_sigma(residual[pre]), 0.1 * abs(np.median(y[pre])), 1e-9)
    return float(abs(np.median(residual[post]) - np.median(residual[pre])) / sigma)


def score(view, parents_of, with_local=True, global_parent=False):
    data = prepared(view)
    binned, is_pre = data["binned"], data["is_pre"]
    result = dict(data["local"]) if with_local else {}
    for kind in PROP:
        columns = {c.rpartition("_")[0]: c for c in binned.columns if c.rpartition("_")[2] == kind}
        columns = {s: c for s, c in columns.items() if s in view.candidates}
        if not columns:
            continue
        matrix = binned[list(columns.values())].to_numpy(dtype=float)
        position = {s: i for i, s in enumerate(columns)}
        total = np.nansum(matrix, axis=1)
        for service, i in position.items():
            plain = data["plain"].get((service, kind))
            if plain is None:
                continue
            if global_parent:
                x = ((total - np.nan_to_num(matrix[:, i])) / max(len(position) - 1, 1)).reshape(-1, 1)
            else:
                idx = [position[p] for p in parents_of(service) if p in position and p != service]
                x = matrix[:, idx] if idx else None
            value = residual_z(matrix[:, i], x, is_pre) if x is not None else None
            # With graph parents the regression may only explain a change away, never add to it.
            value = plain if value is None else (value if global_parent else min(value, plain))
            result[service] = max(result.get(service, 0.0), value)
    return {s: v + 1e-6 * data["all"].get(s, 0.0) for s, v in result.items()}


def build(ctx):
    variants = {"metric_max_z": lambda v: prepared(v)["all"],
                "reg_global": lambda v: score(v, None, global_parent=True)}
    static = graphs.static_graph(ctx.system)
    sources = {}
    if static:
        sources["static"] = lambda v: static
    if ctx.has_traces:
        sources["trace"] = lambda v: graphs.trace_graph(v)

    def parents(graph):
        return lambda service: list(graph.get(service, {}))

    for name, source in sources.items():
        variants[f"reg_{name}"] = lambda v, s=source: score(v, parents(s(v)))
        variants[f"reg_{name}_prop_only"] = lambda v, s=source: score(v, parents(s(v)), with_local=False)
        variants[f"reg_{name}_rev"] = lambda v, s=source: score(v, parents(graphs.reverse(s(v))))
        for seed in (1, 2, 3):
            variants[f"reg_{name}_rl{seed}"] = lambda v, s=source, k=seed: score(
                v, parents(graphs.relabel(s(v), v.candidates, k)))
    return variants
