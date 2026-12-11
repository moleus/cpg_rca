"""Service rankings for one case of the compact store. Reads telemetry only, never labels.

Entry point: rank_case(folder, static_graph, drop=()) -> (scores, aux)
  scores: {variant: {service: score}} (higher = more suspicious; missing services share the last place)
  aux:    label-free facts about the case (candidates, trace-graph distances, graph statistics)
`drop` is a set of services whose telemetry the harness removes (mask study); the harness, not
this code, decides which services to drop.

Variant naming
  primitives      metric_max_z alert_count[_m|_t|_l|_2s] log_error_change log_template_z
                  trace_latency_z trace_error_change
  structure       excl_latency edge_evidence edge_gap spectrum spectrum_e onset_traces onset_metrics onset_gated
  fused           fused_all fused_logs fused_metrics fused_traces fused_trace_struct fused_all_struct
  graph           <method>:<base>:<graph>:<control>
                  method  ppr walk frontier explain
                  base    fused_all fused_logs fused_metrics fused_traces
                  graph   trace static
                  control real rl1 rl2 rl3 rev
  edge controls   edge_evidence:rl1.. edge_gap:rl1..  (callee identities permuted)
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import re
import warnings

import numpy as np
import pandas as pd
from scipy.sparse.csgraph import shortest_path

ERROR_RE = re.compile(r"error|exception|fail|fatal|severe", re.IGNORECASE)
PRE_LEN, POST_LEN = 240.0, 240.0
SEEDS = (1, 2, 3)
BASES = ("fused_all", "fused_logs", "fused_metrics", "fused_traces")
THETA = 0.5          # fixed in advance: anomalous when activation >= THETA (frontier)
RESTART = 0.3        # fixed in advance: restart probability of the personalised walk
DECAY = 0.5          # fixed in advance: weight decay per hop of walk_to_callees
MAX_HOPS = 3
TABLES = ("spans_bin", "spans_op", "spans_svc", "edges", "traces", "logs_bin", "metrics_bin")


class Case:
    def __init__(self, folder: Path, drop=()):
        folder = Path(folder)
        self.meta = json.loads((folder / "meta.json").read_text())
        self.cid = self.meta["case"]
        self.cands = list(self.meta["candidates"])
        self.mask_services = list(self.meta["mask_services"])
        drop = set(drop)
        self.t = {name: pd.read_parquet(folder / f"{name}.parquet") for name in TABLES}
        if drop:
            for name in ("spans_bin", "spans_op", "spans_svc", "logs_bin", "metrics_bin"):
                self.t[name] = self.t[name].loc[~self.t[name].svc.isin(drop)]
            edges = self.t["edges"]
            self.t["edges"] = edges.loc[~edges.caller.isin(drop) & ~edges.callee.isin(drop)]
            clear = 0
            for name in drop:
                if name in self.mask_services:
                    clear |= 1 << self.mask_services.index(name)
            traces = self.t["traces"].copy()
            traces["mask"] = traces["mask"].astype("int64") & np.int64(~clear)
            traces["emask"] = traces["emask"].astype("int64") & np.int64(~clear)
            self.t["traces"] = traces
        self.cache: dict = {}


# ---------------------------------------------------------------- helpers
def rank_normalize(scores: dict, cands) -> dict:
    present = {c: scores[c] for c in cands if c in scores and math.isfinite(scores[c])}
    if not present:
        return {c: 0.0 for c in cands}
    ranks = pd.Series(present).rank(method="average", ascending=True)
    return {c: float(ranks[c] / len(present)) if c in ranks else 0.0 for c in cands}


def rrf(channels: list, cands, k: float = 10.0) -> dict:
    total = {c: 0.0 for c in cands}
    for scores in channels:
        present = {c: scores[c] for c in cands if c in scores and math.isfinite(scores[c])}
        if not present:
            continue
        ranks = pd.Series(present).rank(method="average", ascending=False)
        for name, rank in ranks.items():
            total[name] += 1.0 / (k + rank)
    return total


def robust_sigma_rows(x: np.ndarray) -> np.ndarray:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        med = np.nanmedian(x, axis=1)
        mad = 1.4826 * np.nanmedian(np.abs(x - med[:, None]), axis=1)
        q75, q25 = np.nanpercentile(x, [75, 25], axis=1)
    return np.nan_to_num(np.maximum(mad, (q75 - q25) / 1.349))


def poisson_z(c_pre, c_post, len_pre, len_post):
    return (c_post / len_post - c_pre / len_pre) / np.sqrt(c_post / len_post ** 2 + c_pre / len_pre ** 2
                                                           + 1.0 / (len_pre * len_post))


# ---------------------------------------------------------------- metrics
def metric_frame(case: Case) -> pd.DataFrame:
    """One row per (service, metric): robust z of the median shift and the SimpleRCA-style alert flags."""
    if "metric_frame" in case.cache:
        return case.cache["metric_frame"]
    mb = case.t["metrics_bin"]
    mb = mb.loc[mb.svc.isin(case.cands)]
    if mb.empty:
        frame = pd.DataFrame(columns=["svc", "metric", "z", "alert", "alert2"])
        case.cache["metric_frame"] = frame
        return frame
    piv = mb.pivot_table(index=["svc", "metric"], columns="bin", values="value", aggfunc="mean")
    bins = piv.columns.to_numpy()
    pre = piv.loc[:, bins < 0].to_numpy(float)
    post = piv.loc[:, bins >= 0].to_numpy(float)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        n_pre, n_post = np.isfinite(pre).sum(1), np.isfinite(post).sum(1)
        med_pre, med_post = np.nanmedian(pre, 1), np.nanmedian(post, 1)
        mean_pre, mean_post = np.nanmean(pre, 1), np.nanmean(post, 1)
        sd_pre = np.nan_to_num(np.nanstd(pre, 1))
        p95_pre = np.nanpercentile(pre, 95, axis=1)
    sigma = robust_sigma_rows(pre)
    index = piv.index.to_frame(index=False)
    level = pd.Series(np.abs(med_pre)).groupby(index.metric.to_numpy()).transform("median").to_numpy()
    floor = np.maximum.reduce([sigma, 0.1 * np.abs(med_pre), 0.01 * level + 1e-9])
    z = np.abs(med_post - med_pre) / floor
    ok = (n_pre >= 5) & (n_post >= 5)
    fl = np.maximum.reduce([sd_pre, 0.05 * np.abs(mean_pre), 0.01 * level + 1e-9])
    up = (mean_post > mean_pre + 3 * fl) | (mean_post > p95_pre + fl)
    down = mean_post < mean_pre - 3 * fl
    frame = index.assign(z=np.where(ok, z, np.nan), alert=(up & ok).astype(int), alert2=((up | down) & ok).astype(int))
    case.cache["metric_frame"] = frame
    return frame


def metric_scores(case: Case) -> dict:
    frame = metric_frame(case).dropna(subset=["z"])
    return frame.groupby("svc").z.max().to_dict()


# ---------------------------------------------------------------- logs
def log_scores(case: Case, errors_only: bool) -> dict:
    lb = case.t["logs_bin"]
    lb = lb.loc[lb.svc.isin(case.cands)]
    if lb.empty:
        return {}
    unique = pd.Series(lb.tpl.unique())
    is_err_tpl = dict(zip(unique, unique.map(lambda s: bool(ERROR_RE.search(s)))))
    lb = lb.assign(err=(lb.lvl == 2) | lb.tpl.map(is_err_tpl).fillna(False).to_numpy())
    if errors_only:
        lb = lb.loc[lb.err]
        if lb.empty:
            return {}
    late = lb.bin >= 0
    grouped = lb.assign(post=np.where(late, lb.n, 0), pre=np.where(late, 0, lb.n)).groupby(["svc", "tpl"]).agg(
        c_pre=("pre", "sum"), c_post=("post", "sum")).reset_index()
    z = np.abs(poisson_z(grouped.c_pre.to_numpy(float), grouped.c_post.to_numpy(float), PRE_LEN, POST_LEN))
    return grouped.assign(z=z).groupby("svc").z.max().to_dict()


def log_alerts(case: Case) -> dict:
    lb = case.t["logs_bin"]
    lb = lb.loc[lb.svc.isin(case.cands)]
    unique = pd.Series(lb.tpl.unique())
    is_err_tpl = dict(zip(unique, unique.map(lambda s: bool(re.search(r"error|fail|exception", s, re.I)))))
    lb = lb.loc[(lb.lvl == 2) | lb.tpl.map(is_err_tpl).fillna(False).to_numpy()]
    result = {}
    for svc, group in lb.groupby("svc"):
        c_pre = float(group.loc[group.bin < 0, "n"].sum())
        c_post = float(group.loc[group.bin >= 0, "n"].sum())
        result[svc] = int(c_post >= 3 and c_post > c_pre + 3 * math.sqrt(max(c_pre, 1.0)))
    return result


# ---------------------------------------------------------------- traces
def _pooled_shift(table: pd.DataFrame, mean_col: str, sq_col: str) -> dict:
    """Per service: |sum_w z| / sum_w with z = (post mean - pre mean) / max(pre sd, 0.05) per operation."""
    pre = table.loc[table.window == 0].set_index(["svc", "kind", "op"])
    post = table.loc[table.window == 1].set_index(["svc", "kind", "op"])
    both = pre.join(post, lsuffix="0", rsuffix="1", how="inner")
    both = both.loc[(both.n0 >= 10) & (both.n1 >= 10)]
    if both.empty:
        return {}
    m0, m1 = both[mean_col + "0"] / both.n0, both[mean_col + "1"] / both.n1
    var0 = (both[sq_col + "0"] / both.n0 - m0 ** 2).clip(lower=0)
    z = (m1 - m0) / np.maximum(np.sqrt(var0), 0.05)
    frame = pd.DataFrame({"svc": both.index.get_level_values(0), "w": both.n1.to_numpy(), "zw": (z * both.n1).to_numpy()})
    agg = frame.groupby("svc").agg(w=("w", "sum"), zw=("zw", "sum"))
    return (agg.zw.abs() / agg.w).to_dict()


def trace_latency(case: Case) -> dict:
    op = case.t["spans_op"]
    op = op.loc[(op.kind == 2) & op.svc.isin(case.cands)]
    return _pooled_shift(op, "ld", "ld2")


def exclusive_latency(case: Case) -> dict:
    op = case.t["spans_op"]
    op = op.loc[(op.kind != 1) & op.svc.isin(case.cands)]
    return _pooled_shift(op, "ls", "ls2")


def error_z(n0, e0, n1, e1):
    p0, p1 = e0 / np.maximum(n0, 1), e1 / np.maximum(n1, 1)
    pooled = (e0 + e1) / np.maximum(n0 + n1, 1)
    return np.abs(p1 - p0) / np.sqrt(np.maximum(pooled * (1 - pooled), 1e-4) * (1 / np.maximum(n0, 1) + 1 / np.maximum(n1, 1)))


def trace_error(case: Case) -> dict:
    op = case.t["spans_op"]
    op = op.loc[(op.kind == 2) & op.svc.isin(case.cands)]
    agg = op.groupby(["svc", "window"])[["n", "err"]].sum().unstack("window").fillna(0)
    if agg.empty or ("n", 0) not in agg or ("n", 1) not in agg:
        return {}
    ok = (agg[("n", 0)] >= 5) & (agg[("n", 1)] >= 5)
    z = error_z(agg[("n", 0)], agg[("err", 0)], agg[("n", 1)], agg[("err", 1)])
    return pd.Series(np.asarray(z), index=agg.index)[ok].to_dict()


def trace_alerts(case: Case) -> dict:
    sv = case.t["spans_svc"]
    sv = sv.loc[sv.svc.isin(case.cands) & (sv.kind != 0)]
    pre = sv.loc[sv.window == 0].set_index(["svc", "kind"])
    post = sv.loc[sv.window == 1].set_index(["svc", "kind"])
    both = pre.join(post, lsuffix="0", rsuffix="1", how="inner")
    both = both.loc[(both.n0 >= 10) & (both.n1 >= 10)]
    hit = both.loc[both.p951 >= 3 * both.p950]
    return hit.groupby(level=0).size().to_dict()


def edge_scores(case: Case, permute: dict | None = None) -> tuple[dict, dict]:
    """Client-side view of each callee: shift of call latency (and of the client-minus-server gap)
    and of the client error share, pooled over the callers of a service. `permute` relabels callees."""
    edges = case.t["edges"]
    edges = edges.loc[edges.callee.isin(case.cands) & edges.caller.isin(case.cands + ["loadgenerator"])]
    if permute:
        edges = edges.assign(callee=edges.callee.map(lambda s: permute.get(s, s)))
    pre = edges.loc[edges.window == 0].groupby(["caller", "callee"]).sum(numeric_only=True)
    post = edges.loc[edges.window == 1].groupby(["caller", "callee"]).sum(numeric_only=True)
    both = pre.join(post, lsuffix="0", rsuffix="1", how="inner")
    both = both.loc[(both.n0 >= 10) & (both.n1 >= 10)]
    if both.empty:
        return {}, {}
    m0, m1 = both.lp0 / both.n0, both.lp1 / both.n1
    sd0 = np.sqrt((both.lp20 / both.n0 - m0 ** 2).clip(lower=0))
    z_lat = ((m1 - m0) / np.maximum(sd0, 0.05)).abs()
    g0, g1 = (both.lp0 - both.lc0) / both.n0, (both.lp1 - both.lc1) / both.n1
    sdc0 = np.sqrt((both.lc20 / both.n0 - (both.lc0 / both.n0) ** 2).clip(lower=0))
    z_gap = ((g1 - g0) / np.maximum(np.hypot(sd0, sdc0), 0.05)).abs()
    z_err = pd.Series(error_z(both.n0, both.perr0, both.n1, both.perr1), index=both.index)
    frame = pd.DataFrame({"callee": both.index.get_level_values(1), "w": both.n1.to_numpy(),
                          "lat": (z_lat * both.n1).to_numpy(), "gap": (z_gap * both.n1).to_numpy(),
                          "err": (z_err * both.n1).to_numpy()})
    agg = frame.groupby("callee").sum()
    lat = (agg.lat / agg.w).to_dict()
    err = (agg.err / agg.w).to_dict()
    gap = (agg.gap / agg.w).to_dict()
    ev = rrf([lat, err], list(set(lat) | set(err)))
    return ev, gap


def spectrum(case: Case) -> tuple[dict, dict]:
    tr = case.t["traces"]
    normal = tr.loc[tr.window == 0]
    abnormal = tr.loc[tr.window == 1]
    if abnormal.empty or normal.empty:
        return {}, {}
    limit = normal.groupby("entry_op").entry_dur.agg(lambda s: s.quantile(0.99) if len(s) >= 20 else np.nan)
    fallback = normal.entry_dur.quantile(0.99)
    thr = abnormal.entry_op.map(limit).fillna(fallback)
    bad = ((abnormal.entry_dur > thr) | (abnormal.err > 0)).to_numpy()
    mask = abnormal["mask"].to_numpy(np.int64)
    emask = abnormal["emask"].to_numpy(np.int64)
    n_bad = int(bad.sum())
    ochiai, ochiai_e = {}, {}
    if n_bad < 3:
        return ochiai, ochiai_e
    names = case.mask_services
    for i, name in enumerate(names):
        if name not in case.cands:
            continue
        has = ((mask >> i) & 1).astype(bool)
        ef = int((has & bad).sum())
        ep = int((has & ~bad).sum())
        denom = math.sqrt(n_bad * (ef + ep))
        ochiai[name] = ef / denom if denom else 0.0
        has_e = ((emask >> i) & 1).astype(bool)
        ef_e = int((has_e & bad).sum())
        ochiai_e[name] = math.sqrt(ef_e / n_bad)
    return ochiai, ochiai_e


# ---------------------------------------------------------------- onset
def _first_two(flags: np.ndarray) -> float:
    for i in range(len(flags) - 1):
        if flags[i] and flags[i + 1]:
            return float(i)
    return math.inf


def onset_traces(case: Case) -> dict:
    sb = case.t["spans_bin"]
    sb = sb.loc[(sb.kind == 2) & sb.svc.isin(case.cands)]
    result = {}
    for svc, group in sb.groupby("svc"):
        g = group.set_index("bin")
        mean = (g.ld / g.n).reindex(range(-24, 24))
        err = (g.err / g.n).reindex(range(-24, 24))
        best = math.inf
        for series, floor in ((mean, 0.05), (err, 0.02)):
            pre = series.loc[-24:-1].dropna()
            if len(pre) < 8:
                continue
            mu, sd = pre.mean(), max(pre.std(), floor)
            post = series.loc[0:23]
            best = min(best, _first_two((post - mu).abs().to_numpy() > 3 * sd))
        if math.isfinite(best):
            result[svc] = best * 10.0
    return result


def onset_metrics(case: Case) -> dict:
    frame = metric_frame(case)
    strong = frame.loc[frame.z >= 6]
    if strong.empty:
        return {}
    mb = case.t["metrics_bin"]
    key = set(zip(strong.svc, strong.metric))
    sel = mb.loc[[k in key for k in zip(mb.svc, mb.metric)]]
    result = {}
    for (svc, metric), group in sel.groupby(["svc", "metric"]):
        series = group.set_index("bin").value.reindex(range(-12, 12))
        pre = series.loc[-12:-1].dropna()
        if len(pre) < 5:
            continue
        sd = max(pre.std(), 0.1 * abs(pre.mean()), 1e-9)
        t = _first_two((series.loc[0:11] - pre.mean()).abs().to_numpy() > 3 * sd) * 20.0
        if math.isfinite(t):
            result[svc] = min(result.get(svc, math.inf), t)
    return result


# ---------------------------------------------------------------- graphs
def trace_graph(case: Case) -> dict:
    edges = case.t["edges"]
    edges = edges.loc[(edges.window == 0) & edges.caller.isin(case.cands) & edges.callee.isin(case.cands)]
    graph: dict = {}
    for (caller, callee), n in edges.groupby(["caller", "callee"]).n.sum().items():
        if caller != callee:
            graph.setdefault(caller, {})[callee] = float(n)
    return graph


def clean(graph: dict, cands) -> dict:
    names = set(cands)
    result: dict = {}
    for caller, callees in graph.items():
        if caller not in names:
            continue
        for callee, w in callees.items():
            if callee in names and callee != caller:
                result.setdefault(caller, {})[callee] = w
    return result


def relabel(graph: dict, cands, seed: int) -> dict:
    names = sorted(cands)
    shuffled = list(np.random.default_rng(seed).permutation(names))
    mapping = dict(zip(names, shuffled))
    result: dict = {}
    for caller, callees in graph.items():
        for callee, w in callees.items():
            a, b = mapping.get(caller, caller), mapping.get(callee, callee)
            if a != b:
                result.setdefault(a, {})[b] = w
    return result


def reverse(graph: dict) -> dict:
    result: dict = {}
    for caller, callees in graph.items():
        for callee, w in callees.items():
            result.setdefault(callee, {})[caller] = w
    return result


def adjacency(graph: dict, names: list) -> np.ndarray:
    index = {n: i for i, n in enumerate(names)}
    a = np.zeros((len(names), len(names)))
    for caller, callees in graph.items():
        for callee, w in callees.items():
            if caller in index and callee in index:
                a[index[caller], index[callee]] = w
    return a


def activation(scores: dict, names: list) -> np.ndarray:
    v = np.array([scores.get(n, 0.0) if math.isfinite(scores.get(n, 0.0)) else 0.0 for n in names], float)
    top = v.max() if len(v) else 0.0
    return np.clip(v / top, 0, 1) if top > 0 else np.zeros(len(names))


def m_ppr(a: np.ndarray, adj: np.ndarray) -> np.ndarray:
    n = len(a)
    if a.sum() <= 0:
        return np.zeros(n)
    restart = a / a.sum()
    out = adj.sum(1, keepdims=True)
    trans = np.divide(adj, out, out=np.zeros_like(adj), where=out > 0)  # row i: where a walker at caller i goes
    dangling = (out[:, 0] == 0)
    p = restart.copy()
    for _ in range(60):
        spread = trans.T @ p + p[dangling].sum() * restart
        p = RESTART * restart + (1 - RESTART) * spread
    return p


def m_walk(a: np.ndarray, adj: np.ndarray) -> np.ndarray:
    n = len(a)
    binary = (adj > 0)
    dist = shortest_path(binary.astype(float), directed=True, unweighted=True)
    weight = np.where((dist >= 1) & (dist <= MAX_HOPS), DECAY ** (np.where(np.isfinite(dist), dist, 1) - 1), 0.0)
    return a * (1.0 + weight.T @ a)  # weight[j, i]: caller j reaches callee i


def m_frontier(a: np.ndarray, adj: np.ndarray) -> np.ndarray:
    binary = (adj > 0)
    dist = shortest_path(binary.astype(float), directed=True, unweighted=True)
    anomalous = a >= THETA
    reach = np.isfinite(dist) & (dist >= 1)
    below = (reach & anomalous[None, :]).any(1)  # i has an anomalous descendant
    return a + (anomalous & ~below).astype(float)


def m_explain(a: np.ndarray, adj: np.ndarray) -> np.ndarray:
    n = len(a)
    callee_max = np.array([a[adj[i] > 0].max() if (adj[i] > 0).any() else 0.0 for i in range(n)])
    return np.maximum(0.0, a - callee_max) + 1e-9 * a


METHODS = {"ppr": m_ppr, "walk": m_walk, "frontier": m_frontier, "explain": m_explain}


# ---------------------------------------------------------------- main
def as_dict(names, vector):
    return {n: float(v) for n, v in zip(names, vector)}


def rank_case(folder, static: dict | None, drop=()):
    case = Case(folder, drop)
    cands = case.cands
    scores: dict = {}
    scores["metric_max_z"] = metric_scores(case)
    frame = metric_frame(case)
    am = frame.groupby("svc").alert.sum().to_dict() if len(frame) else {}
    am2 = frame.groupby("svc").alert2.sum().to_dict() if len(frame) else {}
    at, al = trace_alerts(case), log_alerts(case)
    scores["alert_count_m"], scores["alert_count_t"], scores["alert_count_l"] = am, at, al
    scores["alert_count"] = {c: am.get(c, 0) + at.get(c, 0) + al.get(c, 0) for c in cands}
    scores["alert_count_2s"] = {c: am2.get(c, 0) + at.get(c, 0) + al.get(c, 0) for c in cands}
    scores["log_error_change"] = log_scores(case, True)
    scores["log_template_z"] = log_scores(case, False)
    scores["trace_latency_z"] = trace_latency(case)
    scores["trace_error_change"] = trace_error(case)
    scores["excl_latency"] = exclusive_latency(case)
    scores["edge_evidence"], scores["edge_gap"] = edge_scores(case)
    for seed in SEEDS:
        names = sorted(cands)
        perm = dict(zip(names, list(np.random.default_rng(seed).permutation(names))))
        ev, gap = edge_scores(case, perm)
        scores[f"edge_evidence:rl{seed}"], scores[f"edge_gap:rl{seed}"] = ev, gap
    scores["spectrum"], scores["spectrum_e"] = spectrum(case)
    ot, om = onset_traces(case), onset_metrics(case)
    scores["onset_traces"] = {s: -t for s, t in ot.items()}
    scores["onset_metrics"] = {s: -t for s, t in om.items()}
    scores["fused_logs"] = rrf([scores["log_error_change"], scores["log_template_z"]], cands)
    scores["fused_metrics"] = rrf([scores["metric_max_z"]], cands)
    scores["fused_traces"] = rrf([scores["trace_latency_z"], scores["trace_error_change"]], cands)
    scores["fused_all"] = rrf([scores["metric_max_z"], scores["log_error_change"], scores["log_template_z"],
                               scores["trace_latency_z"], scores["trace_error_change"]], cands)
    struct = [scores["trace_latency_z"], scores["trace_error_change"], scores["excl_latency"],
              scores["spectrum"], scores["edge_evidence"], scores["edge_gap"]]
    scores["fused_trace_struct"] = rrf(struct, cands)
    scores["fused_all_struct"] = rrf([scores["metric_max_z"], scores["log_error_change"], scores["log_template_z"]] + struct, cands)
    onset = {}
    gate = activation(scores["fused_all"], cands)
    for i, c in enumerate(cands):
        times = [t for t in (ot.get(c), om.get(c)) if t is not None]
        if times and gate[i] >= 0.3:
            onset[c] = -min(times) + gate[i] * 1e-3
    scores["onset_gated"] = onset
    # graph methods
    observed = clean(trace_graph(case), cands)
    graphs = {"trace": observed}
    if static is not None:
        graphs["static"] = clean(static, cands)
    variants = {}
    for gname, graph in graphs.items():
        variants[(gname, "real")] = graph
        for seed in SEEDS:
            variants[(gname, f"rl{seed}")] = relabel(graph, cands, seed)
        variants[(gname, "rev")] = reverse(graph)
    adj_cache = {key: adjacency(g, cands) for key, g in variants.items()}
    for base in BASES:
        a = activation(scores[base], cands)
        for (gname, control), adj in adj_cache.items():
            for method, function in METHODS.items():
                scores[f"{method}:{base}:{gname}:{control}"] = as_dict(cands, function(a, adj))
    # label-free facts
    obs = observed
    dist = {}
    entry = "ts-ui-dashboard"
    frontier, seen = [entry], {entry: 0}
    full = case.t["edges"]
    full = full.loc[full.window == 0]
    fg: dict = {}
    for caller, callee in zip(full.caller, full.callee):
        fg.setdefault(caller, set()).add(callee)
    while frontier:
        nxt = []
        for node in frontier:
            for nb in fg.get(node, ()):
                if nb not in seen:
                    seen[nb] = seen[node] + 1
                    nxt.append(nb)
        frontier = nxt
    obs_edges = {(u, v) for u, vs in obs.items() for v in vs}
    sta_edges = {(u, v) for u, vs in graphs.get("static", {}).items() for v in vs}
    span_services = set(case.mask_services)
    sta_in = {e for e in sta_edges if e[0] in span_services and e[1] in span_services}
    aux = {"candidates": cands, "depth": seen, "trace_edges": len(obs_edges), "static_edges": len(sta_edges),
           "common_edges": len(obs_edges & sta_edges), "static_edges_among_span_services": len(sta_in),
           "common_among_span": len(obs_edges & sta_in),
           "n_span_services": len(span_services),
           "static_nodes_covering_candidates": len({c for c in cands if c in {n for e in sta_edges for n in e}}),
           "n_anomalous_fused_all": int((activation(scores["fused_all"], cands) >= THETA).sum())}
    return scores, aux


def load_static(path):
    if not path or not Path(path).exists():
        return None
    payload = json.loads(Path(path).read_text())
    return {caller: {callee: 1.0 for callee in callees} for caller, callees in payload["edges"].items()}


if __name__ == "__main__":
    import sys
    static = load_static(sys.argv[2]) if len(sys.argv) > 2 else None
    scores, aux = rank_case(sys.argv[1], static)
    print(len(scores), "variants;", aux)
    for name in ("metric_max_z", "alert_count", "fused_all", "excl_latency", "spectrum", "edge_evidence",
                 "onset_gated", "explain:fused_all:trace:real", "ppr:fused_all:static:real"):
        top = sorted(scores[name].items(), key=lambda kv: -kv[1])[:4]
        print(name, [(k, round(v, 3)) for k, v in top])
