"""E33: logs plus a code-derived graph, no metrics and no traces (deep dive after E30).

Question
    E30 found one condition where a graph adds a lot: logs only, code-level faults, start-up burst
    removed. The explain-away rule on the trace graph moved Top-1 from 0.37 to 0.93 (Online Boutique)
    and from 0.20 to 0.70 (Train Ticket); relabelled graphs stayed at the seed level. Does the same
    hold with a graph that needs no tracing at all (the code-derived static graph), with which log
    signal as the seed, and how far from the root is the loudest service in the graph?

Hypothesis
    With logs only, the loudest service is a CALLER of the faulty service (it logs the failed
    calls). The explain-away rule moves the blame one hop down the call graph. Any correct call
    graph works, also a static one; a wrong graph does not.

Variants (all read logs only, start-up burst removed, except the references)
    seed_<signal>                 the log ranking alone: fused, error, template, novel, volume
    explain_static_<signal>       explain-away on the static graph (OB: CPG projection, TT: source scan)
    explain_trace_<signal>        explain-away on the trace graph of the pre window (needs tracing)
    ppr_static_fused              personalised PageRank on the static graph (reference algorithm)
    explain2_static_fused         explain-away applied twice (two hops)
    explain_static_plus_anchor    RRF of explain_static_fused and the E29 log-to-RPC anchor score
    metric_max_z                  with-metrics reference (baseline of the run)

Controls
    ctl_static_s1..s10            explain_static_fused on a relabelled static graph, 10 seeds
    ctl_trace_s1..s10             explain_trace_fused on a relabelled trace graph, 10 seeds
    ctl_static_reversed           explain-away towards callers
    ctl_static_undirected         explain-away on the undirected static graph (is direction needed?)

Support: explain_static_fused is above every relabelled control and above seed_fused on the
code-fault datasets, and the distance table shows the loudest service one hop above the root.
Refutation: the static graph gives no gain, or relabelled graphs give the same gain.

custom() uses labels for scoring strata only: the graph distance from the top-1 service of
seed_fused to the root (0 = root is loudest, 1 = root is a direct callee, 2, reverse, none).
"""
from __future__ import annotations

import numpy as np

from research.lab import core, graphs, signals
from research.lab.exp import e29_log_anchors as e29
from research.lab.exp import e30_logs_only as e30

META = {"id": "e33", "title": "Logs plus code graph: explain-away without metrics and traces",
        "datasets": ["RE2-OB", "RE2-TT", "RE3-OB", "RE3-TT"], "baseline": "metric_max_z"}

SIGNALS = {"fused": None, "error": "error", "template": "template", "novel": "novel", "volume": "volume"}
SEEDS = tuple(range(1, 11))


def undirected(graph):
    if graph is None:
        return None
    result: dict = {}
    for caller, callees in graph.items():
        for callee, weight in callees.items():
            result.setdefault(caller, {})[callee] = weight
            result.setdefault(callee, {})[caller] = weight
    return result


def build(ctx):
    variants: dict = {}

    def add(name, function):
        variants[name] = e30.stored("e33", name, function)

    def seed(signal):
        key = SIGNALS[signal]
        if key is None:
            return lambda v: e30.fused(e30.log_stats(v, e30.BURST), v.candidates)
        return lambda v: e30.log_stats(v, e30.BURST).get(key, {})
    names = lambda v: list(v.candidates)  # noqa: E731
    src = e30.sources(ctx)

    add("metric_max_z", signals.metric_scores)
    for signal in SIGNALS:
        add(f"seed_{signal}", seed(signal))
        for source_name in ("static", "trace"):
            if source_name in src:
                add(f"explain_{source_name}_{signal}", lambda v, s=seed(signal), g=src[source_name]:
                    e30.explain_scores(s(v), g(v), names(v)))
    fused = seed("fused")
    if "static" in src:
        static = src["static"]
        add("ppr_static_fused", lambda v: e30.ppr_scores(fused(v), static(v), names(v)))
        add("explain2_static_fused", lambda v: e30.explain_scores(
            e30.explain_scores(fused(v), static(v), names(v)), static(v), names(v)))
        add("ctl_static_reversed", lambda v: e30.explain_scores(fused(v), static(v), names(v), True))
        add("ctl_static_undirected", lambda v: e30.explain_scores(fused(v), undirected(static(v)), names(v)))
        anchors = e29.load_anchors(ctx.system)
        add("explain_static_plus_anchor", lambda v: signals.rrf(
            [variants["explain_static_fused"](v), e29.anchor_scores(v, anchors)], v.candidates))
    for source_name in ("static", "trace"):
        if source_name in src:
            for k in SEEDS:
                add(f"ctl_{source_name}_s{k}", lambda v, g=e30.relabelled(src[source_name], k):
                    e30.explain_scores(fused(v), g(v), names(v)))
    return variants


def hops(graph, start, goal, limit=4):
    """Shortest caller->callee path length from start to goal; None when unreachable."""
    if start == goal:
        return 0
    frontier, seen = [start], {start}
    for depth in range(1, limit + 1):
        frontier = [c for n in frontier for c in (graph or {}).get(n, {}) if c not in seen]
        if goal in frontier:
            return depth
        seen.update(frontier)
    return None


def custom(ctx):
    try:
        variants = build(ctx)
        wanted = [n for n in variants if not n.startswith("ctl_")] + [n for n in variants if n.startswith("ctl_")]
        outcomes, scores, truth = e30.case_outcomes(ctx, variants, wanted)
        cids = sorted(truth)
        static = graphs.static_graph(ctx.system) or {}
        reverse = graphs.reverse(static)
        classes: dict = {}
        for cid in cids:
            score = scores["seed_fused"][cid]
            root = truth[cid]["service"]
            if not score:
                label = "no_logs"
            else:
                best = max(score.values())
                tops = [s for s, value in score.items() if value == best]
                down = [hops(static, top, root) for top in tops]
                up = [hops(reverse, top, root) for top in tops]
                if 0 in down:
                    label = "0_root_is_loudest" if len(tops) == 1 else "0_tied"
                elif any(d == 1 for d in down):
                    label = "1_root_is_direct_callee"
                elif any(d is not None for d in down):
                    label = "2plus_root_is_deeper_callee"
                elif any(u is not None for u in up):
                    label = "root_is_a_caller"
                else:
                    label = "not_connected"
            classes.setdefault(label, []).append(cid)

        def spread(prefix):
            values = [float(np.mean([outcomes[n][c]["top1"] for c in cids])) for n in outcomes if n.startswith(prefix)]
            return {"n_controls": len(values), "mean": round(float(np.mean(values)), 4),
                    "min": round(min(values), 4), "max": round(max(values), 4)} if values else None
        shown = [n for n in outcomes if not n.startswith(("ctl_static_s", "ctl_trace_s"))]
        return {
            "audit": "labels are used for scoring strata only; nothing is fitted",
            "n": len(cids),
            "distance_classes": {label: len(group) for label, group in sorted(classes.items())},
            "by_distance": {label: {n: e30.compare(outcomes[n], outcomes["seed_fused"], group) for n in shown}
                            for label, group in sorted(classes.items())},
            "relabel_static_top1": spread("ctl_static_s"),
            "relabel_trace_top1": spread("ctl_trace_s"),
            "roots": sorted({truth[c]["service"] for c in cids}),
        }
    except Exception as error:  # keep the runner's result file
        return {"error": f"{type(error).__name__}: {error}"}
