"""E31 Hard subset: where the root is not the loudest, does a graph recover it?

Question. Round 1 found that the faulty service is nearly always the most anomalous one, so a graph
has little room. On the cases where the best non-graph ranking does NOT put the root first, does a
dependency graph move the root up? And does it do so more than a wrong graph, and without pushing
the root down on the cases that were already right (regression to the mean)?

Hypothesis. A real graph (caller -> callee) helps on the hard subset because a root that is quieter
than its callers is explained by their anomalies. The relabelled and the reversed graphs also
reshuffle ranks; if they help as much on the hard subset, the gain is regression to the mean, which
the easy subset exposes (a random reshuffle hurts there).

Datasets: all nine (RE1/RE2/RE3 x OB/SS/TT). RE1 and SS have no traces; traces exist for OB and TT in
RE2/RE3. A static code graph exists for OB (`ob_cpg`) and TT (`tt_source`), also for RE1-OB/TT.

Variants
  metric_max_z        baseline: largest robust z over the service's metrics
  all_fused           best non-graph ranking: RRF (k = 10) of metric_max_z, log template z (when the dataset has
                      logs) and trace latency z (when it has traces). RE1 has metrics only, so it equals the baseline
  Graph methods on all_fused seeds (T = trace graph of the pre window, S = static code graph):
  ppr_T, ppr_S               personalised PageRank, restart 0.15, blame flows caller -> callee (towards callees)
  rwr_reverse_T, rwr_reverse_S   the same walk on the reversed graph (blame flows callee -> caller)
  explain_away_T, explain_away_S soft explain-away: score minus the largest score among callees (E02)
  deepest_anomalous_T, deepest_anomalous_S  among services with score above the per-case median, those with no
                      anomalous callee are put first (hard frontier); order inside groups by score
  ppr_corrgraph      PageRank on a metric-only correlation graph: undirected edge between two services when the
                      absolute Pearson correlation of any of their workload / latency-50 / latency-90 series in the
                      PRE window [-300, 0) exceeds 0.6. Computed for every dataset (needed for RE1-* and *-SS,
                      which have no traces; for the others it is an extra comparison)
Controls (label-free), named by family F in {ppr_trace, explain_trace, deepest_trace, ppr_static, explain_static,
deepest_static, ppr_corr}
  ctl_relabel_F_s1..s3   the same algorithm on the same graph with service identities permuted (seeds 1-3)
  ctl_reversed_F         the same algorithm on the reversed graph (not for ppr_corr: the graph is undirected).
                         ctl_reversed_ppr_trace and ctl_reversed_ppr_static equal rwr_reverse_T and rwr_reverse_S
  no-graph twin: all_fused.

Label-free difficulty strata (custom): margin = (s1 - s2) / s1 between the top-1 and top-2 baseline
(metric_max_z) scores; the lowest third of margins per dataset is the "ambiguous" tercile.

custom() (labels only at scoring time; no fitting). Per dataset: n; n_hard (root not uniquely first
under all_fused) and n_hard_metric (the same for metric_max_z). For every variant and each stratum:
n, Top-1, Top-3, MRR, mean rank, and helped / hurt (number of cases where the root rank improved /
worsened against the DEFINING ranking of the stratum). Strata: hard_fused / easy_fused (defined by all_fused),
hard_metric / easy_metric (defined by metric_max_z), margin_low / margin_mid / margin_high (terciles of the
label-free margin, reference all_fused), plus per fault type on all cases and on hard_fused. The net
per variant is helped on the hard subset minus hurt on the easy subset; `family_net` lists the net of
each family next to its relabel and reversed controls.

Support. net of the real graph is clearly positive and above its relabel/reversed controls, with hard-
subset Top-1 above all_fused. Refutation. Controls have the same net, or net is about zero or negative:
the "help" on the hard subset is paid for by hurting the easy subset.
"""
from __future__ import annotations

import warnings

import numpy as np

from research.lab import signals
from research.lab.exp import e30_logs_only as common

META = {"id": "e31", "title": "Hard subset: graph recovery where the root is not the loudest",
        "datasets": ["RE1-OB", "RE1-SS", "RE1-TT", "RE2-OB", "RE2-SS", "RE2-TT", "RE3-OB", "RE3-SS", "RE3-TT"],
        "baseline": "metric_max_z"}

SEEDS = (1, 2, 3)
RESTART = 0.15
CORR_THRESHOLD = 0.6
CORR_KINDS = ("workload", "latency-50", "latency-90")


def corr_graph(view):
    """Undirected metric-correlation graph of the pre window (label-free)."""
    def make():
        names = set(view.candidates)
        frame = view.metrics(view.pre[0], view.pre[1])
        cols = sorted((c for c in frame.columns if c != "t" and signals.split_metric(c)[0] in names
                       and signals.split_metric(c)[1] in CORR_KINDS), key=lambda c: signals.split_metric(c)[0])
        if len(frame) < 10 or len(cols) < 2:
            return {}
        x = frame[cols].to_numpy(dtype=float, na_value=np.nan)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            median = np.nanmedian(x, axis=0)
        x = np.where(np.isfinite(x), x, np.where(np.isfinite(median), median, 0.0)[None, :])
        x = x - x.mean(axis=0)
        sd = x.std(axis=0)
        z = np.where((sd > 1e-12)[None, :], x / np.where(sd > 1e-12, sd, 1.0)[None, :], 0.0)
        c = np.abs(z.T @ z) / len(z)
        owner = [signals.split_metric(col)[0] for col in cols]
        starts = [i for i in range(len(owner)) if i == 0 or owner[i] != owner[i - 1]]
        block = np.maximum.reduceat(np.maximum.reduceat(c, starts, axis=0), starts, axis=1)
        services = [owner[i] for i in starts]
        graph: dict = {}
        for i, a in enumerate(services):
            for j, b in enumerate(services):
                if i != j and block[i, j] > CORR_THRESHOLD:
                    graph.setdefault(a, {})[b] = 1
        return graph
    return common.memo((view.dataset, view.cid, view.shift, "corr_graph"), make)


def deepest(base: dict, graph, names, reverse=False) -> dict:
    if graph is None:
        return {}
    present = np.array([n in base and np.isfinite(base[n]) for n in names])
    if not present.any():
        return {}
    z = np.array([base[n] if p else 0.0 for n, p in zip(names, present)], dtype=float)
    anomalous = present & (z > float(np.median(z[present])))
    explained = (common.matrix(graph, names, reverse) @ anomalous.astype(float)) > 0
    frontier = anomalous & ~explained
    score = z + (float(z[present].max()) + 1.0) * frontier
    return {n: float(s) for n, s, p in zip(names, score, present) if p}


def family_table(ctx):
    """family -> {'real': name, 'relabel': [...], 'reversed': name or None}."""
    src = common.sources(ctx)
    families = {}
    for kind, short in (("trace", "T"), ("static", "S")):
        if kind in src:
            families[f"ppr_{kind}"] = {"real": f"ppr_{short}", "reversed": f"ctl_reversed_ppr_{kind}"}
            families[f"explain_{kind}"] = {"real": f"explain_away_{short}", "reversed": f"ctl_reversed_explain_{kind}"}
            families[f"deepest_{kind}"] = {"real": f"deepest_anomalous_{short}", "reversed": f"ctl_reversed_deepest_{kind}"}
    families["ppr_corr"] = {"real": "ppr_corrgraph", "reversed": None}
    for family, entry in families.items():
        entry["relabel"] = [f"ctl_relabel_{family}_s{k}" for k in SEEDS]
    return families


def build(ctx):
    variants: dict = {}

    def add(name, function):
        variants[name] = common.stored("e31", name, function)

    def names(view):
        return list(view.candidates)

    def fused(view):
        channels = [signals.metric_scores(view)]
        if view.has_logs:
            channels.append(signals.log_scores(view))
        if view.has_traces:
            channels.append(signals.trace_scores(view, what="latency"))
        return signals.rrf(channels, view.candidates)
    add("metric_max_z", signals.metric_scores)
    add("all_fused", fused)

    def seed(view):
        return variants["all_fused"](view)
    algorithms = {
        "ppr": lambda graph, v, reverse: common.ppr_scores(seed(v), graph, names(v), RESTART, reverse),
        "explain": lambda graph, v, reverse: common.explain_scores(seed(v), graph, names(v), reverse),
        "deepest": lambda graph, v, reverse: deepest(seed(v), graph, names(v), reverse)}
    real_names = {"ppr": "ppr_{}", "explain": "explain_away_{}", "deepest": "deepest_anomalous_{}"}
    src = common.sources(ctx)
    src["corr"] = lambda v: corr_graph(v)
    for kind, short in (("trace", "T"), ("static", "S"), ("corr", "C")):
        if kind not in src:
            continue
        source = src[kind]
        for algo, function in algorithms.items():
            if kind == "corr" and algo != "ppr":
                continue
            family = f"{algo}_{kind}"
            real = "ppr_corrgraph" if kind == "corr" else real_names[algo].format(short)
            add(real, lambda v, f=function, s=source: f(s(v), v, False))
            for k in SEEDS:
                add(f"ctl_relabel_{family}_s{k}", lambda v, f=function, s=common.relabelled(source, k): f(s(v), v, False))
            if kind != "corr":
                add(f"ctl_reversed_{family}", lambda v, f=function, s=source: f(s(v), v, True))
                if algo == "ppr":
                    add(f"rwr_reverse_{short}", lambda v, f=function, s=source: f(s(v), v, True))
    return variants


def margins(scores: dict, cids) -> dict:
    """Label-free: relative gap between the top-1 and top-2 baseline scores."""
    result = {}
    for cid in cids:
        values = sorted((float(v) for v in scores.get(cid, {}).values() if np.isfinite(v)), reverse=True)
        result[cid] = (values[0] - values[1]) / values[0] if len(values) > 1 and values[0] > 0 else 0.0
    return result


def custom(ctx):
    try:
        variants = build(ctx)
        outcomes, scores, truth = common.case_outcomes(ctx, variants, list(variants))
        cids = sorted(truth)
        fused, metric = outcomes["all_fused"], outcomes["metric_max_z"]
        gap = margins(scores["metric_max_z"], cids)
        order = sorted(cids, key=lambda c: (gap[c], c))
        third = len(order) // 3
        terciles = {"margin_low": order[:third] or order[:1], "margin_mid": order[third:len(order) - third],
                    "margin_high": order[len(order) - third:]}
        strata = {"hard_fused": ([c for c in cids if fused[c]["top1"] < 1.0], fused),
                  "easy_fused": ([c for c in cids if fused[c]["top1"] >= 1.0], fused),
                  "hard_metric": ([c for c in cids if metric[c]["top1"] < 1.0], metric),
                  "easy_metric": ([c for c in cids if metric[c]["top1"] >= 1.0], metric)}
        strata.update({name: (members, fused) for name, members in terciles.items()})
        table = {}
        for variant, own in outcomes.items():
            row = {name: common.compare(own, ref, members) for name, (members, ref) in strata.items()}
            faults = {}
            for fault in sorted({truth[c]["fault"] for c in cids}):
                of_fault = [c for c in cids if truth[c]["fault"] == fault]
                hard = [c for c in of_fault if fused[c]["top1"] < 1.0]
                faults[fault] = {"all": common.compare(own, fused, of_fault), "hard_fused": common.compare(own, fused, hard)}
            row["per_fault"] = faults
            hard, easy = row["hard_fused"], row["easy_fused"]
            if hard and easy:
                row["net_fused"] = hard["helped"] - easy["hurt"]
            hard, easy = row["hard_metric"], row["easy_metric"]
            if hard and easy:
                row["net_metric"] = hard["helped"] - easy["hurt"]
            table[variant] = row

        def net(name, key="net_fused"):
            return table[name].get(key) if name in table else None
        family_net = {family: {"real": net(e["real"]), "relabel": [net(n) for n in e["relabel"]],
                               "reversed": net(e["reversed"]) if e["reversed"] else None,
                               "real_metric_ref": net(e["real"], "net_metric")}
                      for family, e in family_table(ctx).items()}
        corr_edges = [sum(len(v) for v in corr_graph(view).values()) for view in core_views(ctx)]
        return {"audit": "labels are used only to define strata and score; nothing is fitted",
                "n": len(cids), "n_hard": len(strata["hard_fused"][0]), "n_hard_metric": len(strata["hard_metric"][0]),
                "margin_definition": "(s1 - s2) / s1 of metric_max_z; margin_low = lowest third per dataset",
                "margin_tercile_sizes": {k: len(v) for k, v in terciles.items()},
                "mean_corr_graph_directed_edges": round(float(np.mean(corr_edges)), 1) if corr_edges else None,
                "candidates": len(ctx.candidates),
                "strata_note": "hard = tie-aware top1 < 1 under the defining ranking; helped/hurt compare mean tie rank",
                "table": table, "family_net": family_net}
    except Exception as error:
        return {"error": f"{type(error).__name__}: {error}"}


def core_views(ctx, limit=10):
    from research.lab import core
    _, views = core.open_dataset(ctx)
    for i, view in enumerate(views()):
        if i >= limit:
            break
        yield view
