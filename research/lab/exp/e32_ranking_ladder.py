"""E32 Ranking ladder: what does each ranking principle buy?

Question. How much better is each ranking than no ranking and than a primitive ranking, and which
features carry the signal? A ladder from nothing to a fused and graph-based ranking.

Hypothesis. Most of the accuracy comes from one step: a baseline-normalised change of one metric kind
(z score). Raw levels and label priors stay near the random expectation; fusion and graphs add little.
Single kinds win on the fault types they match (cpu z on cpu faults, latency z on delay, ...).

Datasets: all nine. Rungs that need logs or traces exist only where the dataset has them.

Variants
  no ranking      uniform (all equal; tie-aware expectation = chance), alphabetical (fixed order of names;
                  carries no information, a second "no ranking" with a fixed tie-break)
  label prior     prior_frequency, in custom() only (it needs labels); see below
  raw features    raw_max_level (post-window mean of each metric min-max scaled over its own [-300, 180)
                  range, maximum over the service's metrics; no baseline), raw_log_volume (post-window line count)
  normalised      z_cpu, z_mem, z_diskio, z_socket, z_error, z_latency (latency-50 and latency-90), z_workload:
                  robust z of that kind only (signals.metric_table); log_template_z; trace_scores (span latency z)
  aggregation     metric_max_z (max over kinds, the baseline), metric_mean_z (mean over the kinds present of the
                  per-kind maximum), metric_sum_top2 (sum of the two largest per-kind z), metric_count_anomalous
                  (number of kinds with z above 3; many ties, left as ties)
  change point    earliest_onset (the first post-boundary time at which a metric stays at least 3 floors away from
                  its pre median for 5 consecutive samples; earlier is more suspicious; floor as in metric_table),
                  largest_step (|median post - median pre| / pre MAD, floor max(MAD, 1e-3 |median|, 1e-9), maximum over metrics)
  cross-modal     rrf_all (RRF k = 10), max_all (maximum of rank-normalised scores), borda_all (sum of them) over
                  metric_max_z, log_template_z (if logs) and trace latency (if traces)
  ablation        max_z_no_<kind> for each of the seven kinds: metric_max_z without that kind
  graph           ppr_trace_on_rrf (personalised PageRank on the pre-window trace graph seeded by rrf_all),
                  ppr_static_on_rrf (the code graph, OB and TT only)
Controls
  ctl_relabel_s1 (trace graph with permuted identities, same walk), ctl_relabel_static_s1 (the same for the code
  graph); uniform and alphabetical are the no-information controls of the whole ladder; the ablations show which kind
  is needed.

custom() (labels used for scoring only; split stated)
  per_fault: for each fault type, Top-1 of every single feature kind (z_* kinds, log_template_z, trace_scores) and of
  metric_max_z, the list of kinds with the best Top-1 and n. Choosing the best kind per fault type is descriptive
  and optimistic (selected on the scored data); it is not a fitted rule.
  prior_frequency_lofto: label prior with leave-one-fault-type-out: score(s) = number of cases with a DIFFERENT fault
  type whose root is s; nothing from the scored fault type is used. In a balanced design this is near uniform.
  prior_frequency_logo: leave-one-(service, fault)-group-out. Known to be biased in a balanced design: the held-out
  service has one group fewer, so it is ranked last (below chance). It is reported only to show that pitfall.
  uniform_expected_top1 = 1 / number of candidates.

Support. Rungs without baseline normalisation (raw, prior, alphabetical, uniform) sit near chance; z of one kind is
within a few points of metric_max_z; fusion and graph add little. Refutation. A raw or prior rung is close to the
baseline, which would mean that the benchmark is solvable without normalisation or labels.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd

from research.lab import core, signals
from research.lab.exp import e30_logs_only as common

META = {"id": "e32", "title": "Ranking ladder: from no ranking to fused and graph rankings",
        "datasets": ["RE1-OB", "RE1-SS", "RE1-TT", "RE2-OB", "RE2-SS", "RE2-TT", "RE3-OB", "RE3-SS", "RE3-TT"],
        "baseline": "metric_max_z"}

KINDS = {"cpu": ["cpu"], "mem": ["mem"], "diskio": ["diskio"], "socket": ["socket"], "error": ["error"],
         "latency": ["latency-50", "latency-90"], "workload": ["workload"]}
RESTART = 0.15
ONSET_Z = 3.0
ONSET_RUN = 5


def table(view):
    return common.memo((view.dataset, view.cid, view.shift, "mtable"),
                       lambda: signals.metric_table(view).dropna(subset=["z"]))


def kind_scores(view, kinds) -> dict:
    t = table(view)
    t = t.loc[t.kind.isin(kinds)]
    return t.groupby("service")["z"].max().to_dict() if len(t) else {}


def kind_matrix(view) -> pd.DataFrame:
    """service x kind-group maximum z."""
    t = table(view)
    frames = {}
    for group, kinds in KINDS.items():
        part = t.loc[t.kind.isin(kinds)]
        if len(part):
            frames[group] = part.groupby("service")["z"].max()
    return pd.DataFrame(frames)


def raw_arrays(view):
    """Per-metric statistics from the raw series, vectorised; label-free."""
    def make():
        names = set(view.candidates)
        frame = view.metrics(view.pre[0], view.post[1])
        cols = [c for c in frame.columns if c != "t" and signals.split_metric(c)[0] in names]
        if not cols:
            return None
        t = frame.t.to_numpy(float)
        x = frame[cols].to_numpy(dtype=float, na_value=np.nan)
        before, after = x[t < view.pre[1]], x[t >= view.post[0]]
        if len(before) < 5 or len(after) < 5:
            return None
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            med_pre = np.nanmedian(before, axis=0)
            mad = 1.4826 * np.nanmedian(np.abs(before - med_pre), axis=0)
            q75, q25 = np.nanpercentile(before, [75, 25], axis=0)
            med_post = np.nanmedian(after, axis=0)
            mean_post = np.nanmean(after, axis=0)
            lo, hi = np.nanmin(x, axis=0), np.nanmax(x, axis=0)
        return {"cols": cols, "service": np.array([signals.split_metric(c)[0] for c in cols]),
                "kind": np.array([signals.split_metric(c)[1] for c in cols]),
                "t_post": t[t >= view.post[0]], "after": after, "med_pre": med_pre, "mad": mad,
                "sigma": np.maximum(mad, (q75 - q25) / 1.349), "med_post": med_post, "mean_post": mean_post,
                "lo": lo, "hi": hi}
    return common.memo((view.dataset, view.cid, view.shift, "raw"), make)


def per_service_max(info, values) -> dict:
    series = pd.Series(values).where(np.isfinite(values))
    return series.groupby(info["service"]).max().dropna().to_dict()


def raw_max_level(view) -> dict:
    info = raw_arrays(view)
    if info is None:
        return {}
    span = info["hi"] - info["lo"]
    with np.errstate(all="ignore"):
        level = np.where(span > 1e-12, (info["mean_post"] - info["lo"]) / span, np.nan)
    return per_service_max(info, level)


def largest_step(view) -> dict:
    info = raw_arrays(view)
    if info is None:
        return {}
    floor = np.maximum.reduce([info["mad"], 1e-3 * np.abs(info["med_pre"]), np.full(len(info["mad"]), 1e-9)])
    with np.errstate(all="ignore"):
        step = np.abs(info["med_post"] - info["med_pre"]) / floor
    return per_service_max(info, step)


def earliest_onset(view) -> dict:
    info = raw_arrays(view)
    if info is None:
        return {}
    kind = pd.Series(info["kind"])
    family = kind.groupby(kind).transform(lambda s: np.nanmedian(np.abs(info["med_pre"][s.index])))
    floor = np.maximum.reduce([info["sigma"], 0.1 * np.abs(info["med_pre"]), 0.01 * family.to_numpy() + 1e-9])
    with np.errstate(all="ignore"):
        flag = np.abs(info["after"] - info["med_pre"][None, :]) / floor[None, :] >= ONSET_Z
    flag = np.nan_to_num(flag.astype(float)) > 0
    n = len(flag)
    if n < ONSET_RUN:
        return {}
    runs = np.lib.stride_tricks.sliding_window_view(flag, ONSET_RUN, axis=0).all(axis=-1)   # (n - run + 1, m)
    first = np.where(runs.any(axis=0), runs.argmax(axis=0), -1)
    onset = np.where(first >= 0, info["t_post"][np.maximum(first, 0)], np.inf)
    horizon = float(view.post[1])
    score = np.where(np.isfinite(onset), horizon + 1.0 - onset, np.nan)
    return per_service_max(info, score)


def log_volume(view) -> dict:
    logs = view.logs(view.post[0], view.post[1])
    counts = logs.groupby("service").size() if len(logs) else {}
    return {s: float(counts.get(s, 0)) for s in view.candidates}


def channels(view, names=("metric", "log", "trace")) -> list:
    result = []
    if "metric" in names:
        result.append(kind_scores(view, sum(KINDS.values(), [])))
    if "log" in names and view.has_logs:
        result.append(common.memo((view.dataset, view.cid, view.shift, "logz"), lambda: signals.log_scores(view)))
    if "trace" in names and view.has_traces:
        result.append(common.memo((view.dataset, view.cid, view.shift, "tracez"),
                                  lambda: signals.trace_scores(view, what="latency")))
    return result


def normalised(view) -> list:
    return [signals.rank_normalize(c, view.candidates) for c in channels(view)]


def build(ctx):
    variants: dict = {}

    def add(name, function):
        variants[name] = common.stored("e32", name, function)

    add("uniform", lambda v: {s: 1.0 for s in v.candidates})
    add("alphabetical", lambda v: {s: -float(i) for i, s in enumerate(sorted(v.candidates))})
    add("raw_max_level", raw_max_level)
    if ctx.has_logs:
        add("raw_log_volume", log_volume)
    for kind, members in KINDS.items():
        add(f"z_{kind}", lambda v, m=members: kind_scores(v, m))
    if ctx.has_logs:
        add("log_template_z", lambda v: channels(v, ("log",))[0])
    if ctx.has_traces:
        add("trace_scores", lambda v: channels(v, ("trace",))[0])
    all_kinds = sum(KINDS.values(), [])
    add("metric_max_z", lambda v: kind_scores(v, all_kinds))
    add("metric_mean_z", lambda v: kind_matrix(v).mean(axis=1, skipna=True).dropna().to_dict())
    add("metric_sum_top2", lambda v: kind_matrix(v).apply(
        lambda row: float(np.sort(row.dropna().to_numpy())[-2:].sum()), axis=1).to_dict())
    add("metric_count_anomalous", lambda v: (kind_matrix(v) > 3.0).sum(axis=1).astype(float).to_dict())
    add("earliest_onset", earliest_onset)
    add("largest_step", largest_step)
    add("rrf_all", lambda v: signals.rrf(channels(v), v.candidates))
    add("max_all", lambda v: pd.DataFrame(normalised(v)).max(axis=0).to_dict())
    add("borda_all", lambda v: pd.DataFrame(normalised(v)).sum(axis=0).to_dict())
    for kind, members in KINDS.items():
        rest = [k for k in all_kinds if k not in members]
        add(f"max_z_no_{kind}", lambda v, r=rest: kind_scores(v, r))

    def names(view):
        return list(view.candidates)
    src = common.sources(ctx)
    if "trace" in src:
        add("ppr_trace_on_rrf", lambda v: common.ppr_scores(variants["rrf_all"](v), src["trace"](v), names(v), RESTART))
        add("ctl_relabel_s1", lambda v: common.ppr_scores(
            variants["rrf_all"](v), common.relabelled(src["trace"], 1)(v), names(v), RESTART))
    if "static" in src:
        add("ppr_static_on_rrf", lambda v: common.ppr_scores(variants["rrf_all"](v), src["static"](v), names(v), RESTART))
        add("ctl_relabel_static_s1", lambda v: common.ppr_scores(
            variants["rrf_all"](v), common.relabelled(src["static"], 1)(v), names(v), RESTART))
    return variants


def prior_outcomes(truth: dict, candidates, mode: str) -> dict:
    """Label prior: how often a service was the root in cases outside the held-out group."""
    result = {}
    for cid, label in truth.items():
        if mode == "lofto":
            pool = [t["service"] for t in truth.values() if t["fault"] != label["fault"]]
        else:
            pool = [t["service"] for t in truth.values()
                    if not (t["fault"] == label["fault"] and t["service"] == label["service"])]
        counts = pd.Series(pool).value_counts().to_dict()
        result[cid] = core.outcome({s: float(counts.get(s, 0)) for s in candidates}, candidates, label["service"])
    return result


def custom(ctx):
    try:
        variants = build(ctx)
        single = [f"z_{k}" for k in KINDS] + [n for n in ("log_template_z", "trace_scores") if n in variants]
        outcomes, _, truth = common.case_outcomes(ctx, variants, single + ["metric_max_z"])
        cids = sorted(truth)
        per_fault = {}
        for fault in sorted({truth[c]["fault"] for c in cids}):
            members = [c for c in cids if truth[c]["fault"] == fault]
            top1 = {n: common.table(o, members)["top1"] for n, o in outcomes.items()}
            best = max(top1[n] for n in single)
            per_fault[fault] = {"n": len(members), "top1": top1,
                                "best_single_kinds": [n for n in single if top1[n] >= best - 1e-9]}
        return {"audit": "labels are used for scoring and for the label prior only; the per-fault best kind is "
                         "descriptive, selected on the scored data, not a fitted rule",
                "n": len(cids), "uniform_expected_top1": round(1.0 / len(ctx.candidates), 4),
                "per_fault": per_fault,
                "prior_frequency_lofto": {"split": "leave one fault type out; counts of roots in the other fault types",
                                          **common.table(prior_outcomes(truth, ctx.candidates, "lofto"), cids)},
                "prior_frequency_logo": {"split": "leave one (service, fault) group out; biased below chance in a "
                                                  "balanced design, shown to expose the pitfall",
                                         **common.table(prior_outcomes(truth, ctx.candidates, "logo"), cids)}}
    except Exception as error:
        return {"error": f"{type(error).__name__}: {error}"}
