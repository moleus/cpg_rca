"""Label-free rankers for the Nezha case windows. Nothing here opens labels.json.

Evidence channels (service -> score >= 0), sets of channels fused with reciprocal rank fusion,
and graph methods that take the fused set as the per-service anomaly a(s) = score / max score.
"""
from __future__ import annotations

import math
import re

import numpy as np
import pandas as pd

from research.lab import graphs, signals

PRE_METRIC = (-300.0, 0.0)
POST_METRIC = (0.0, 180.0)
START_WORDS = re.compile(r"\bstarted\b|\bstarting\b|listening on|Started .* in .* seconds|server started|initializ|"
                         r"application (is )?(ready|started)|tomcat started", re.IGNORECASE)
SETS = {
    "logs": ["log_vol", "log_tmax", "log_err"],
    "traces": ["tr_lat", "tr_excl", "tr_vol"],
    "metrics": ["m_max"],
    "lt": ["log_vol", "log_tmax", "log_err", "tr_lat", "tr_excl", "tr_vol"],
    "all": ["log_vol", "log_tmax", "log_err", "tr_lat", "tr_excl", "tr_vol", "m_max"],
    "logs_new": ["log_vol", "log_tmax", "log_err", "log_new"],
    "lt_new": ["log_vol", "log_tmax", "log_err", "log_new", "tr_lat", "tr_excl", "tr_vol"],
    "all_new": ["log_vol", "log_tmax", "log_err", "log_new", "tr_lat", "tr_excl", "tr_vol", "m_max"],
}
GRAPH_SETS = ["logs", "traces", "metrics", "lt", "all", "logs_new"]
PRIMITIVE = {"logs": "log_vol", "traces": "tr_lat", "metrics": "m_max", "lt": "tr_lat", "all": "m_max", "logs_new": "log_new",
             "lt_new": "tr_lat", "all_new": "m_max"}
ALGOS = ["ppr", "fr1", "frT", "fb", "blind", "fs"]
SEEDS = (1, 2, 3)


class Case:
    def __init__(self, folder, normal_folder, info, hidden: str | None = None):
        self.cid, self.info, self.hidden = info["cid"], info, hidden
        self.candidates = list(info["candidates"])
        self._folder, self._normal = folder, normal_folder
        logs = pd.read_parquet(folder / "logs.parquet")
        spans = pd.read_parquet(folder / "traces.parquet")
        metrics = pd.read_parquet(folder / "metrics.parquet")
        nlogs = pd.read_parquet(normal_folder / "logs.parquet")
        names = set(self.candidates)
        logs, spans, nlogs = (f.loc[f.service.isin(names)] for f in (logs, spans, nlogs))
        if hidden is not None:
            logs, spans = logs.loc[logs.service != hidden], spans.loc[spans.service != hidden]
            nlogs = nlogs.loc[nlogs.service != hidden]
            metrics = metrics.drop(columns=[c for c in metrics.columns if c.split("__")[0] == hidden])
        self.logs, self.spans, self.metrics, self.nlogs = logs, spans, metrics, nlogs
        tmin = min(float(spans.t.min()) if len(spans) else -60.0, float(logs.t.min()) if len(logs) else -60.0)
        tmax = max(float(spans.t.max()) if len(spans) else 60.0, float(logs.t.max()) if len(logs) else 60.0)
        self.len_pre, self.len_post = max(-tmin, 1.0), max(tmax, 1.0)

    def has_telemetry(self) -> set:
        seen = set(self.logs.loc[self.logs.t >= 0, "service"]) | set(self.spans.loc[self.spans.t >= 0, "service"])
        seen |= {c.split("__")[0] for c in self.metrics.columns if "__" in c}
        return seen & set(self.candidates)


def _z(c_pre, c_post, case):
    return signals.poisson_z(np.asarray(c_pre, float), np.asarray(c_post, float), case.len_pre, case.len_post)


# ---------------------------------------------------------------- evidence channels
def log_channels(case: Case) -> dict:
    out = {k: {} for k in ("log_vol", "log_tmax", "log_err", "log_new", "log_start", "log_drop")}
    lg = case.logs
    if lg.empty:
        return out
    post = lg.t >= 0
    table = lg.assign(post=post).groupby(["service", "key", "post"]).size().unstack(fill_value=0)
    for col in (False, True):
        if col not in table:
            table[col] = 0
    table = table.rename(columns={False: "c_pre", True: "c_post"}).reset_index()
    table["z"] = _z(table.c_pre, table.c_post, case)
    out["log_tmax"] = table.assign(a=table.z.abs()).groupby("service")["a"].max().to_dict()
    out["log_drop"] = table.assign(a=(-table.z).clip(lower=0)).groupby("service")["a"].max().to_dict()
    total = table.groupby("service")[["c_pre", "c_post"]].sum()
    out["log_vol"] = dict(zip(total.index, np.abs(_z(total.c_pre, total.c_post, case))))
    errs = lg.loc[lg.err].assign(post=post[lg.err])
    if len(errs):
        e = errs.groupby(["service", "post"]).size().unstack(fill_value=0)
        for col in (False, True):
            if col not in e:
                e[col] = 0
        out["log_err"] = dict(zip(e.index, np.clip(_z(e[False], e[True], case), 0, None)))
    known = set(zip(table.service[table.c_pre > 0], table.key[table.c_pre > 0]))
    if len(case.nlogs):
        known |= set(zip(case.nlogs.service, case.nlogs.key))
    fresh = table.loc[(table.c_post > 0) & np.array([(s, k) not in known for s, k in zip(table.service, table.key)])]
    if len(fresh):
        out["log_new"] = np.log1p(fresh.groupby("service")["c_post"].sum()).to_dict()
        starts = fresh.loc[fresh.key.map(lambda k: bool(START_WORDS.search(k)))]
        if len(starts):
            out["log_start"] = starts.groupby("service")["c_post"].sum().astype(float).to_dict()
    return out


def self_time(spans: pd.DataFrame) -> pd.Series:
    kids = spans.groupby(["trace", "parent"]).dur.sum()
    idx = pd.MultiIndex.from_arrays([spans.trace, spans.span])
    taken = kids.reindex(idx).fillna(0.0).to_numpy()
    return pd.Series(np.clip(spans.dur.to_numpy() - taken, 0.0, None), index=spans.index)


def _shift_max(spans: pd.DataFrame, column: str) -> dict:
    result = {}
    for (service, _), group in spans.groupby(["service", "op"]):
        a, b = group.loc[group.t < 0, column].to_numpy(float), group.loc[group.t >= 0, column].to_numpy(float)
        if len(a) < 5 or len(b) < 5:
            continue
        x, y = np.log1p(a), np.log1p(b)
        z = abs(float(np.median(y) - np.median(x))) / max(signals.robust_sigma(x), 0.05)
        result[service] = max(result.get(service, 0.0), z)
    return result


def trace_channels(case: Case) -> dict:
    sp = case.spans
    out = {"tr_lat": {}, "tr_excl": {}, "tr_vol": {}}
    if sp.empty:
        return out
    sp = sp.assign(selft=self_time(sp))
    out["tr_lat"] = _shift_max(sp, "dur")
    out["tr_excl"] = _shift_max(sp, "selft")
    t = sp.assign(post=sp.t >= 0).groupby(["service", "post"]).size().unstack(fill_value=0)
    for col in (False, True):
        if col not in t:
            t[col] = 0
    out["tr_vol"] = dict(zip(t.index, np.abs(_z(t[False], t[True], case))))
    return out


def metric_channel(case: Case) -> dict:
    m = case.metrics
    if m.empty:
        return {}
    pre = m.loc[(m.t >= PRE_METRIC[0]) & (m.t < PRE_METRIC[1])]
    post = m.loc[(m.t >= POST_METRIC[0]) & (m.t <= POST_METRIC[1])]
    rows = []
    for column in m.columns:
        if "__" not in column:
            continue
        a, b = pre[column].to_numpy(float), post[column].to_numpy(float)
        a, b = a[np.isfinite(a)], b[np.isfinite(b)]
        if len(a) < 3 or len(b) < 2:
            continue
        rows.append((column.split("__")[0], column.split("__")[1], float(np.median(a)), float(np.median(b) - np.median(a)),
                     signals.robust_sigma(a)))
    table = pd.DataFrame(rows, columns=["service", "kind", "level", "shift", "sigma"])
    if table.empty:
        return {}
    family = table.groupby("kind")["level"].transform(lambda s: s.abs().median())
    floor = np.maximum.reduce([table.sigma.to_numpy(), 0.1 * table.level.abs().to_numpy(), 0.01 * family.to_numpy() + 1e-9])
    table["z"] = table["shift"].abs() / floor
    return table.groupby("service")["z"].max().to_dict()


def channels(case: Case) -> dict:
    out = {}
    out.update(log_channels(case))
    out.update(trace_channels(case))
    out["m_max"] = metric_channel(case)
    return out


def fuse(chs: dict, names: list, candidates: list, k: float = 10.0) -> dict:
    return signals.rrf([chs[n] for n in names], candidates, k=k)


def anomaly(scores: dict, candidates: list) -> dict:
    top = max((v for v in scores.values() if math.isfinite(v)), default=0.0)
    return {c: (scores.get(c, 0.0) / top if top > 0 else 0.0) for c in candidates}


# ---------------------------------------------------------------- graphs
def trace_graph(case: Case) -> dict:
    sp = case.spans
    if sp.empty:
        return {}
    names = set(case.candidates)
    parents = sp[["trace", "span", "service"]].drop_duplicates(["trace", "span"]).rename(
        columns={"span": "parent", "service": "caller"})
    joined = sp.merge(parents, on=["trace", "parent"], how="inner")
    cross = joined.loc[joined.caller != joined.service]
    direct = list(zip(cross.caller, cross.service))
    named = []
    for service, op in zip(sp.service, sp.op):
        target = graphs.op_target(op, names)
        if target and target != service:
            named.append((service, target))
    graph: dict = {}
    seen = set(direct)
    for pair in direct:
        graph.setdefault(pair[0], {}).setdefault(pair[1], 0)
        graph[pair[0]][pair[1]] += 1
    for pair in named:
        if pair not in seen:
            graph.setdefault(pair[0], {}).setdefault(pair[1], 0)
            graph[pair[0]][pair[1]] += 1
    return clean(graph, case.candidates)


def clean(graph: dict, candidates) -> dict:
    names = set(candidates)
    result: dict = {}
    for caller, callees in graph.items():
        if caller in names:
            for callee, weight in callees.items():
                if callee in names and callee != caller:
                    result.setdefault(caller, {})[callee] = weight
    return result


def ppr(graph: dict, a: dict, candidates: list, alpha: float = 0.7) -> dict:
    index = {c: i for i, c in enumerate(candidates)}
    n = len(candidates)
    v = np.array([a[c] for c in candidates], float)
    v = v / v.sum() if v.sum() > 0 else np.full(n, 1.0 / n)
    P = np.zeros((n, n))
    for u, vs in graph.items():
        for w, weight in vs.items():
            P[index[u], index[w]] = float(weight)
    row = P.sum(axis=1, keepdims=True)
    P = np.where(row > 0, P / np.where(row > 0, row, 1), v[None, :])
    p = v.copy()
    for _ in range(200):
        nxt = (1 - alpha) * v + alpha * (P.T @ p)
        if np.abs(nxt - p).sum() < 1e-12:
            p = nxt
            break
        p = nxt
    return dict(zip(candidates, p))


def frontier(graph: dict, a: dict, candidates: list, transitive: bool) -> dict:
    out = {}
    for c in candidates:
        below = graphs.descendants(graph, c) if transitive else set(graph.get(c, {}))
        out[c] = a[c] - max((a[d] for d in below), default=0.0) + 1e-6 * a[c]
    return out


def blind(graph: dict, a: dict, candidates: list) -> dict:
    callers: dict = {}
    for u, vs in graph.items():
        for w in vs:
            callers.setdefault(w, []).append(u)
    out = {}
    for s in candidates:
        best = 0.0
        for c in callers.get(s, []):
            others = max((a[t] for t in graph[c] if t != s), default=0.0)
            best = max(best, a[c] - others)
        out[s] = best
    return out


def graph_scores(algo: str, graph: dict, a: dict, candidates: list, present: set) -> dict:
    if algo == "ppr":
        return ppr(graph, a, candidates)
    if algo == "fr1":
        return frontier(graph, a, candidates, False)
    if algo == "frT":
        return frontier(graph, a, candidates, True)
    b = blind(graph, a, candidates)
    if algo == "blind":
        return b
    if algo == "fs":
        # silent services (no telemetry after the boundary) with a clearly unexplained anomalous caller are placed above all reporting services
        return {c: (a[c] if c in present else (1.0 + b[c] if b[c] >= 0.1 else 0.0)) for c in candidates}
    return {c: (a[c] if c in present else b[c]) for c in candidates}  # fb: own anomaly when the service reports, else blind


def graph_sources(case: Case, static) -> dict:
    """name -> graph. The trace graph is read from the case spans (any time); static comes from code."""
    base = {"trace": trace_graph(case)}
    if static is not None:
        base["static"] = clean(static, case.candidates)
    out = {}
    for name, g in base.items():
        out[name] = g
        for seed in SEEDS:
            out[f"{name}-rl{seed}"] = graphs.relabel(g, case.candidates, seed)
        out[f"{name}-rev"] = graphs.reverse(g)
    return out


def all_variants(case: Case, static) -> tuple[dict, dict]:
    """Returns (variant -> scores, channel dict). All variants are label-free."""
    chs = channels(case)
    cands = case.candidates
    fused = {name: fuse(chs, members, cands) for name, members in SETS.items()}
    variants = {"rand": {c: 0.0 for c in cands}}
    for name, scores in chs.items():
        variants[f"ev:{name}"] = scores
    for name, scores in fused.items():
        variants[f"set:{name}"] = scores
    present = case.has_telemetry()
    sources = graph_sources(case, static)
    flat = {c: 1.0 for c in cands}
    for source, g in sources.items():  # structure-only control: restart uniformly, no evidence
        variants[f"g:ppr:{source}:uniform"] = ppr(g, flat, cands)
    for sname in GRAPH_SETS:
        a = anomaly(fused[sname], cands)
        for source, g in sources.items():
            for algo in ALGOS:
                variants[f"g:{algo}:{source}:{sname}"] = graph_scores(algo, g, a, cands, present)
    return variants, chs
