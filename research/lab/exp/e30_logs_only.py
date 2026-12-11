"""E30 Logs only: what remains when metrics are not exported and only logs are written?

Question. If a team has logs but no metrics, how well do log-only rankings find the root service,
and does a dependency graph (traces of the pre window, or code) add anything on top of logs?

Hypothesis (from round 1). (a) Log rankings are strong on RE3 only because the faulty service
restarts and writes start-up lines; with that signature removed they fall. (b) A graph helps
logs-only rankings only when the root is not the loudest log source. (c) The log-to-RPC anchors of
the code graph (E29) add evidence for services that are quiet themselves.

Datasets: RE2-{OB,SS,TT}, RE3-{OB,SS,TT} (RE1 has no logs).

Variants (service ranking from LOGS ONLY unless the name says otherwise; windows pre (-300,0), post (0,180))
  log_volume_z            |Poisson z| of the service's line count, post against pre
  log_error_words         increase (z > 0 only) of lines whose template has an error keyword
  log_template_z          largest |rate z| over the service's templates (as signals.log_scores)
  log_novel               number of templates in the post window that were not seen in [-720, 0)
  log_fused               reciprocal rank fusion (k = 10) of the four signals above
  <same five>_nostart     the same, after removing the start-up burst per service as in E26:
                          from the first start-up line after the boundary whose template was rare before
                          (E26 `first_startup`), 60 s of that service's lines are dropped and the post window
                          rate length is shortened by the cut
  log_fused_nostart_strict  extra sweep: burst cut as above AND every start-up-like line
                          (E26 wide start-up regex) removed from the post window
  log_ppr_trace           personalised PageRank (E01 power iteration, restart 0.15, blame flows caller -> callee)
                          on the trace graph of the PRE window, seeds = log_fused_nostart
  log_explain_trace       soft explain-away (E02 `soft`): score - max score of callees, on the trace graph
  log_ppr_static          the same walk on the code graph (OB `ob_cpg`, TT `tt_source`); none for SS
  log_anchor              RRF of log_fused_nostart and the E29 CPG log-to-RPC anchor evidence (OB, TT)
  metric_max_z            reference WITH metrics (the baseline, as in E00)
  metric_plus_logs        reference WITH metrics: RRF of metric_max_z and log_fused_nostart

Controls (all label-free; same graph and algorithm with the identity changed)
  ctl_relabel_s1..s3      log_ppr_trace on the trace graph with service identities permuted (seeds 1-3)
  ctl_reversed            log_ppr_trace on the reversed trace graph (blame flows callee -> caller)
  ctl_relabel_explain_s1..s3, ctl_reversed_explain   the same two controls for log_explain_trace
  ctl_relabel_static_s1..s3, ctl_reversed_static     the same two controls for log_ppr_static
  ctl_anchor_perm1..3     log_anchor with the anchor targets permuted (wrong links)
  no-graph twin: log_fused_nostart itself.
The control names without a family mean the PPR on the trace graph, the primary graph family, fixed in
advance (the best family is not known before scoring, so every family has its own controls).

custom() (labels are used for scoring strata only, nothing is fitted): per dataset, the list of
[first, last] rank positions of the root under log_fused_nostart and under log_fused, the number of
cases n, the hard subset (root is not uniquely first under log_fused_nostart) and its size, and on that
hard subset (and on all cases) Top-1, Top-3, MRR, mean rank of every variant and control.

Support. log_fused_nostart is far below log_fused on RE3 (restart leak confirmed); on the hard subset a
graph variant beats log_fused_nostart and its relabel/reversed controls on n large enough to matter.
Refutation. Controls match the real graph on the hard subset, or no graph variant improves the no-graph twin.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from research.lab import core, graphs, signals
from research.lab.exp import e01_pagerank as e01
from research.lab.exp import e26_restart_leak as e26
from research.lab.exp import e29_log_anchors as e29

META = {"id": "e30", "title": "Logs only: log rankings, restart removal and graphs on logs",
        "datasets": ["RE2-OB", "RE2-SS", "RE2-TT", "RE3-OB", "RE3-SS", "RE3-TT"], "baseline": "metric_max_z"}

BURST = 60.0
RESTART = 0.15
SEEDS = (1, 2, 3)
_CACHE: dict = {}
_RESULTS: dict = {}


# ---- shared helpers (also imported by e31 and e32) -------------------------------------------------

def memo(key, make, limit=40):
    if key not in _CACHE:
        if len(_CACHE) >= limit:
            _CACHE.pop(next(iter(_CACHE)))
        _CACHE[key] = make()
    return _CACHE[key]


def stored(ns, name, function):
    """Cache a variant result per (experiment, dataset, case, window); custom() reuses it."""
    def run(view):
        key = (ns, view.dataset, view.cid, view.shift, name)
        if key not in _RESULTS:
            _RESULTS[key] = function(view)
        return _RESULTS[key]
    return run


def clean(graph, candidates):
    names = set(candidates)
    result: dict = {}
    for caller, callees in graph.items():
        if caller not in names:
            continue
        for callee, weight in callees.items():
            if callee in names and callee != caller:
                result.setdefault(caller, {})[callee] = weight
    return result


def observed(view):
    """Trace graph of the pre window, built once per case window."""
    return memo((view.dataset, view.cid, view.shift, "trace_graph"), lambda: graphs.trace_graph(view))


def sources(ctx):
    """name -> function(view) -> cleaned graph (or None without evidence); 'trace' and 'static'."""
    result = {}
    static = graphs.static_graph(ctx.system)
    if ctx.has_traces:
        result["trace"] = lambda v: clean(observed(v), v.candidates) if v.has_traces else None
    if static is not None:
        result["static"] = lambda v: clean(static, v.candidates)
    return result


def relabelled(source, seed):
    def run(view):
        graph = source(view)
        return None if graph is None else clean(graphs.relabel(graph, view.candidates, seed), view.candidates)
    return run


def matrix(graph, names, reverse=False):
    """a[i, j] = 1 when i calls j (j calls i when reverse)."""
    index = {n: i for i, n in enumerate(names)}
    a = np.zeros((len(names), len(names)))
    for caller, callees in graph.items():
        for callee in callees:
            a[index[caller], index[callee]] = 1.0
    return a.T if reverse else a


def seeds_vector(base: dict, names):
    values = np.array([base.get(n, 0.0) for n in names], dtype=float)
    return np.where(np.isfinite(values) & (values > 0), values, 0.0)


def ppr_scores(base: dict, graph, names, restart=RESTART, reverse=False) -> dict:
    values = seeds_vector(base, names)
    if graph is None or values.sum() <= 0:
        return {}
    pi = e01.ppr(matrix(graph, names, reverse), values / values.sum(), restart)
    return dict(zip(names, pi.tolist()))


def explain_scores(base: dict, graph, names, reverse=False) -> dict:
    """E02 soft rule: part of the score that no callee (caller when reverse) explains."""
    if graph is None:
        return {}
    present = np.array([n in base and np.isfinite(base[n]) for n in names])
    if not present.any():
        return {}
    z = np.array([base[n] if p else 0.0 for n, p in zip(names, present)], dtype=float)
    other = np.where(matrix(graph, names, reverse) > 0, z[None, :], -np.inf).max(axis=1)
    other = np.where(np.isfinite(other), other, 0.0)
    top = float(z.max())
    score = np.maximum(z - other, 0.0) + (1e-9 * z / top if top > 0 else 0.0)
    return {n: float(s) for n, s, p in zip(names, score, present) if p}


def mean_rank(outcome: dict) -> float:
    return (outcome["first"] + outcome["last"]) / 2.0


def case_outcomes(ctx, variants: dict, names):
    """(outcomes[name][cid], scores[name][cid], truth) on the fault window. Labels: scoring only."""
    index, views = core.open_dataset(ctx)
    truth = core.load_truth(ctx)
    outcomes = {n: {} for n in names if n in variants}
    scores = {n: {} for n in outcomes}
    for view in views():
        for name in outcomes:
            try:
                score = variants[name](view) or {}
            except Exception:
                score = {}
            scores[name][view.cid] = score
            outcomes[name][view.cid] = core.outcome(score, view.candidates, truth[view.cid]["service"])
        view.release()
    return outcomes, scores, truth


def table(outcomes: dict, cids) -> dict | None:
    rows = [outcomes[c] for c in cids if c in outcomes]
    if not rows:
        return None
    return {"n": len(rows), "top1": round(float(np.mean([o["top1"] for o in rows])), 4),
            "top3": round(float(np.mean([o["top3"] for o in rows])), 4),
            "mrr": round(float(np.mean([o["rr"] for o in rows])), 4),
            "mean_rank": round(float(np.mean([mean_rank(o) for o in rows])), 3)}


def compare(outcomes: dict, reference: dict, cids) -> dict | None:
    """table() plus the number of cases where the root rank improved / worsened against the reference."""
    result = table(outcomes, cids)
    if result is None:
        return None
    pairs = [(mean_rank(outcomes[c]), mean_rank(reference[c])) for c in cids if c in outcomes and c in reference]
    result["helped"] = sum(1 for a, b in pairs if a < b - 1e-9)
    result["hurt"] = sum(1 for a, b in pairs if a > b + 1e-9)
    return result


# ---- log signals --------------------------------------------------------------------------------

def log_stats(view, burst=None, strict=False) -> dict:
    """Four per-service log signals; burst = seconds cut after the first start-up line (E26)."""
    def make():
        logs = e26.tables(view)
        if not len(logs):
            return {}
        pre_len = view.pre[1] - view.pre[0]
        post_len = float(view.post[1])
        lengths: dict = {}
        if burst:
            starts = e26.first_startup(logs)
            if starts:
                begin = logs.service.map(starts)
                cut = begin.notna() & (logs.t >= begin) & (logs.t < begin + burst)
                logs = logs.loc[~cut]
                lengths = {s: max(post_len - (min(b + burst, post_len) - b), 1.0) for s, b in starts.items()}
        if strict:
            logs = logs.loc[~((logs.t >= 0) & logs.startup_wide)]
        pre = logs.loc[(logs.t >= view.pre[0]) & (logs.t < 0)]
        post = logs.loc[logs.t >= 0]
        services = sorted(logs.service.unique())

        def rate_z(frame_pre, frame_post, signed=False):
            a = frame_pre.groupby("service").size().reindex(services, fill_value=0).to_numpy(float)
            b = frame_post.groupby("service").size().reindex(services, fill_value=0).to_numpy(float)
            lens = np.array([lengths.get(s, post_len) for s in services])
            z = signals.poisson_z(a, b, pre_len, lens)
            return dict(zip(services, (np.maximum(z, 0.0) if signed else np.abs(z)).tolist()))
        volume = rate_z(pre, post)
        error = rate_z(pre.loc[pre.error], post.loc[post.error], signed=True)
        a = pre.groupby(["service", "key"]).size().rename("a")
        b = post.groupby(["service", "key"]).size().rename("b")
        keyed = pd.concat([a, b], axis=1).fillna(0).reset_index()
        if len(keyed):
            lens = keyed.service.map(lengths).fillna(post_len).to_numpy(float)
            z = np.abs(signals.poisson_z(keyed.a.to_numpy(float), keyed.b.to_numpy(float), pre_len, lens))
            template = keyed.assign(z=z).groupby("service")["z"].max().to_dict()
        else:
            template = {}
        seen = logs.loc[logs.t < 0, ["service", "key"]].drop_duplicates()
        fresh = post[["service", "key"]].drop_duplicates()
        if len(fresh):
            known = pd.MultiIndex.from_frame(fresh).isin(pd.MultiIndex.from_frame(seen)) if len(seen) \
                else np.zeros(len(fresh), dtype=bool)
            novel = fresh.loc[~known].groupby("service").size().reindex(services, fill_value=0).astype(float).to_dict()
        else:
            novel = {s: 0.0 for s in services}
        return {"volume": volume, "error": error, "template": template, "novel": novel}
    return memo((view.dataset, view.cid, view.shift, "logstats", burst, strict), make)


def fused(stats: dict, candidates) -> dict:
    if not stats:
        return {}
    return signals.rrf([stats["volume"], stats["error"], stats["template"], stats["novel"]], candidates)


# ---- experiment -----------------------------------------------------------------------------------

GRAPH_FAMILIES = ("log_ppr_trace", "log_explain_trace", "log_ppr_static")


def build(ctx):
    variants: dict = {}

    def add(name, function):
        variants[name] = stored("e30", name, function)

    add("metric_max_z", signals.metric_scores)
    for suffix, burst in (("", None), ("_nostart", BURST)):
        add(f"log_volume_z{suffix}", lambda v, b=burst: log_stats(v, b).get("volume", {}))
        add(f"log_error_words{suffix}", lambda v, b=burst: log_stats(v, b).get("error", {}))
        add(f"log_template_z{suffix}", lambda v, b=burst: log_stats(v, b).get("template", {}))
        add(f"log_novel{suffix}", lambda v, b=burst: log_stats(v, b).get("novel", {}))
        add(f"log_fused{suffix}", lambda v, b=burst: fused(log_stats(v, b), v.candidates))
    add("log_fused_nostart_strict", lambda v: fused(log_stats(v, BURST, True), v.candidates))

    def seed(view):
        return variants["log_fused_nostart"](view)
    names = lambda v: list(v.candidates)  # noqa: E731
    src = sources(ctx)
    family_sources = {"log_ppr_trace": "trace", "log_explain_trace": "trace", "log_ppr_static": "static"}
    controls = {"log_ppr_trace": ("ctl_relabel", "ctl_reversed"),
                "log_explain_trace": ("ctl_relabel_explain", "ctl_reversed_explain"),
                "log_ppr_static": ("ctl_relabel_static", "ctl_reversed_static")}

    def algorithm(family, source, reverse):
        if family == "log_explain_trace":
            return lambda v: explain_scores(seed(v), source(v), names(v), reverse)
        return lambda v: ppr_scores(seed(v), source(v), names(v), RESTART, reverse)
    for family, source_name in family_sources.items():
        if source_name not in src:
            continue
        source = src[source_name]
        add(family, algorithm(family, source, False))
        relabel_name, reversed_name = controls[family]
        for k in SEEDS:
            add(f"{relabel_name}_s{k}", algorithm(family, relabelled(source, k), False))
        add(reversed_name, algorithm(family, source, True))

    if ctx.system in ("ob", "tt"):
        anchors = e29.load_anchors(ctx.system)
        add("log_anchor", lambda v: signals.rrf([seed(v), e29.anchor_scores(v, anchors)], v.candidates))
        for k in SEEDS:
            add(f"ctl_anchor_perm{k}", lambda v, k=k: signals.rrf(
                [seed(v), e29.anchor_scores(v, anchors, e29.permuted_targets(anchors, k, v.candidates))], v.candidates))
    add("metric_plus_logs", lambda v: signals.rrf([variants["metric_max_z"](v), seed(v)], v.candidates))
    return variants


def custom(ctx):
    try:
        variants = build(ctx)
        outcomes, _, truth = case_outcomes(ctx, variants, list(variants))
        cids = sorted(truth)
        reference = outcomes["log_fused_nostart"]
        hard = [c for c in cids if reference[c]["top1"] < 1.0]
        easy = [c for c in cids if reference[c]["top1"] >= 1.0]
        return {
            "audit": "labels are used for scoring strata only; nothing is fitted",
            "n": len(cids), "n_hard": len(hard), "n_easy": len(easy),
            "hard_definition": "root is not uniquely first under log_fused_nostart (tie-aware top1 < 1)",
            "root_rank_log_fused_nostart": [[reference[c]["first"], reference[c]["last"]] for c in cids],
            "root_rank_log_fused": [[outcomes["log_fused"][c]["first"], outcomes["log_fused"][c]["last"]] for c in cids],
            "hard": {n: compare(o, reference, hard) for n, o in outcomes.items()},
            "easy": {n: compare(o, reference, easy) for n, o in outcomes.items()},
            "all": {n: compare(o, reference, cids) for n, o in outcomes.items()}}
    except Exception as error:  # keep the runner's result file
        return {"error": f"{type(error).__name__}: {error}"}
