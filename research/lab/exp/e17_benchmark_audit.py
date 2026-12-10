"""E17 Benchmark audit: which datasets can be solved by trivial shortcuts?

Question
    A high Top-1 only proves something when no trivial, non-diagnostic signal reaches it. Which
    shortcuts (constant order, who logs most, a container that stops reporting, a restart line)
    score well on each dataset, and how much of the score of the plain metric baseline is
    already available to them?

Hypothesis
    Some injected faults (pod kill, CPU/memory stress, delay) leave artefacts that are unrelated
    to fault diagnosis: a killed or restarted container stops reporting metrics or logs and prints
    startup lines. Such shortcuts will approach the metric baseline on part of the data. Also the
    set of root services is smaller than the candidate list and unevenly used, so a constant
    guess is better than 1/candidates.

Variants (all label-free; each is a service -> score map)
    metric_max_z            baseline (signals.metric_scores)
    alphabetical            constant order of the candidate names (earlier name = more suspicious)
    most_logs               number of log lines of the service in [-300,180)
    most_spans              number of spans of the service in [-300,180)
    metric_missing_gap      sum over the service's metrics of (missing share in post - missing
                            share in pre); uses signals.metric_table missing_pre/missing_post and
                            the number of rows of each window as its length
    metric_first_nan        earliest time in post at which a metric of the service becomes NaN
                            (earlier = higher score); only metrics that were finite in at least 90%
                            of the pre rows are used, so permanently empty columns are ignored
    log_gap                 longest silence of the service's logs inside post divided by its mean
                            pre inter-arrival time (the mean inter-arrival is floored at 1 s;
                            services with fewer than 2 pre lines are skipped)
    log_restart_lines       number of post lines that match a startup pattern (started, starting,
                            listening on, Started .* in .* seconds, Tomcat started, server started,
                            initializ, Running on, gRPC server, ready; case-insensitive) and whose
                            template occurred at most once in pre ("absent or rare")
    single_metric_<kind>    max z over one metric kind only, for each of the 8 kinds
    container_resource_only max z over cpu, mem, diskio, socket
    app_kpi_only            max z over error, latency-50, latency-90, workload

Controls
    alphabetical is the constant-order control (a method must beat it). The runner's control
    window (shifted by -360 s) gives the separation AUROC: a shortcut that depends on the fault
    window would separate fault from control, a static shortcut (alphabetical, most_logs) would
    not.

custom(ctx) - label-using audit that needs no fitting (reads labels on purpose)
    class prior: number of distinct root services, share of the most frequent root service (the
    best constant predictor Top-1, optimistic because it knows the majority class), chance level
    1/candidates, Top-1 of the alphabetical constant order, and a leave-one-case-out constant
    predictor (majority class of the other cases of the same dataset).
    candidate universe: number of candidates vs number of services that are ever a root cause, and
    the list of never-root services. Top-1 of metric_max_z with the candidate list restricted to
    the ever-root set, computed with core.outcome. THE RESTRICTED NUMBER IS AN OPTIMISTIC BOUND:
    the restriction itself is built from the labels of all cases including the scored one. A
    second number restricts to the ever-root set of the other cases only (leave one case out;
    a case whose root service occurs once is then counted as a miss) and is the honest estimate.

Support / refutation
    Support for "the dataset is shortcut-prone": any trivial variant (alphabetical, most_logs,
    metric_missing_gap, log_gap, log_restart_lines, metric_first_nan) has Top-1 whose interval
    overlaps the baseline, or the best constant predictor is far above chance. Refutation: all
    shortcuts stay near chance and clearly below the baseline.
"""
from __future__ import annotations

import functools
import re
import time

import numpy as np
import pandas as pd

from research.lab import core, signals

META = {"id": "e17", "title": "Benchmark audit: trivial shortcuts",
        "datasets": ["RE1-OB", "RE1-SS", "RE1-TT", "RE2-OB", "RE2-SS", "RE2-TT", "RE3-OB", "RE3-SS", "RE3-TT"],
        "baseline": "metric_max_z"}

KINDS = ["cpu", "mem", "diskio", "socket", "error", "latency-50", "latency-90", "workload"]
RESOURCE = ["cpu", "mem", "diskio", "socket"]
APP_KPI = ["error", "latency-50", "latency-90", "workload"]
STARTUP = re.compile("|".join([r"started", r"starting", r"listening on", r"Started .* in .* seconds", r"Tomcat started",
                               r"server started", r"initializ", r"Running on", r"gRPC server", r"ready"]), re.IGNORECASE)
RARE_PRE = 1
CUSTOM_SECONDS = 600

_TABLES: dict = {}


@functools.lru_cache(maxsize=600_000)
def _msg_info(message: str):
    return signals.template(message), bool(STARTUP.search(message))


def _table(view) -> pd.DataFrame:
    key = (view.cid, view.shift)
    if key not in _TABLES:
        if len(_TABLES) > 4:
            _TABLES.clear()
        _TABLES[key] = signals.metric_table(view)
    return _TABLES[key]


def _z_scores(view, kinds=None) -> dict:
    table = _table(view)
    if "z" not in table:
        return {}
    table = table.dropna(subset=["z"])
    if kinds is not None:
        table = table.loc[table.kind.isin(kinds)]
    return table.groupby("service")["z"].max().to_dict()


def _alphabetical(view) -> dict:
    return {name: float(-i) for i, name in enumerate(sorted(view.candidates))}


def _most_logs(view) -> dict:
    logs = view.logs(view.pre[0], view.post[1])
    return {k: float(v) for k, v in logs.service.value_counts().items() if k in set(view.candidates)}


def _most_spans(view) -> dict:
    spans = view.traces(view.pre[0], view.post[1])
    if spans.empty:
        return {}
    return {k: float(v) for k, v in spans.service.value_counts().items() if k in set(view.candidates)}


def _missing_rates(view) -> pd.DataFrame:
    """service, metric rows: missing share pre and post. Uses the metric_table columns when present."""
    table = _table(view)
    if "missing_pre" in table:
        n_pre = (table.n_pre + table.missing_pre).clip(lower=1)
        n_post = (table.n_post + table.missing_post).clip(lower=1)
        return pd.DataFrame({"service": table.service, "gap": table.missing_post / n_post - table.missing_pre / n_pre})
    frame = view.metrics(view.pre[0], view.post[1])  # fallback: metric_table returned its empty shape
    before, after = frame.loc[frame.t < view.pre[1]], frame.loc[frame.t >= view.post[0]]
    rows = []
    for column in frame.columns:
        service, _ = signals.split_metric(column)
        if column != "t" and service in view.candidates and len(before) and len(after):
            rows.append({"service": service, "gap": after[column].isna().mean() - before[column].isna().mean()})
    return pd.DataFrame(rows, columns=["service", "gap"])


def _metric_missing_gap(view) -> dict:
    rates = _missing_rates(view)
    return rates.groupby("service")["gap"].sum().to_dict() if len(rates) else {}


def _metric_first_nan(view) -> dict:
    frame = view.metrics(view.pre[0], view.post[1])
    if frame.empty:
        return {}
    t = frame.t.to_numpy(float)
    in_pre, in_post = t < view.pre[1], t >= view.post[0]
    if not in_pre.any() or not in_post.any():
        return {}
    candidates = set(view.candidates)
    cols = [c for c in frame.columns if c != "t" and signals.split_metric(c)[0] in candidates]
    values = frame[cols].to_numpy(float)
    usable = np.isfinite(values[in_pre]).mean(axis=0) >= 0.9
    missing = np.isnan(values[in_post])
    t_post = t[in_post]
    result: dict = {}
    length = view.post[1] - view.post[0]
    for i in np.flatnonzero(usable & missing.any(axis=0)):
        first = float(t_post[int(np.argmax(missing[:, i]))]) - view.post[0]
        score = length - first + 1.0
        service = signals.split_metric(cols[i])[0]
        result[service] = max(result.get(service, 0.0), score)
    return result


def _log_gap(view) -> dict:
    logs = view.logs(view.pre[0], view.post[1])
    if logs.empty:
        return {}
    pre0, pre1, post0, post1 = view.pre[0], view.pre[1], view.post[0], view.post[1]
    result: dict = {}
    for service, group in logs.groupby("service"):
        if service not in view.candidates:
            continue
        t = np.sort(group.t.to_numpy(float))
        n_pre = int((t < pre1).sum())
        if n_pre < 2:
            continue
        edges = np.concatenate(([pre0], t, [post1]))
        starts, ends = edges[:-1], edges[1:]
        in_post = ends > post0
        silence = float(np.max(ends[in_post] - np.maximum(starts[in_post], post0)))
        typical = max((pre1 - pre0) / n_pre, 1.0)
        result[service] = silence / typical
    return result


def _log_restart_lines(view) -> dict:
    logs = view.logs(view.pre[0], view.post[1])
    if logs.empty:
        return {}
    unique = pd.Series(logs.message.unique())
    info = [_msg_info(m) for m in unique]
    template_of = dict(zip(unique, [i[0] for i in info]))
    startup_of = dict(zip(unique, [i[1] for i in info]))
    frame = logs.assign(template=logs.message.map(template_of), startup=logs.message.map(startup_of),
                        late=logs.t >= view.post[0], early=logs.t < view.pre[1])
    pre_counts = frame.loc[frame.early].groupby(["service", "template"]).size().rename("c_pre")
    post = frame.loc[frame.late & frame.startup].join(pre_counts, on=["service", "template"])
    post = post.assign(c_pre=post.c_pre.fillna(0))
    rare = post.loc[post.c_pre <= RARE_PRE]
    return {k: float(v) for k, v in rare.groupby("service").size().items() if k in set(view.candidates)}


def build(ctx):
    variants = {"metric_max_z": lambda v: _z_scores(v),
                "alphabetical": _alphabetical,
                "metric_missing_gap": _metric_missing_gap,
                "metric_first_nan": _metric_first_nan}
    for kind in KINDS:
        variants[f"single_metric_{kind}"] = lambda v, k=kind: _z_scores(v, [k])
    variants["container_resource_only"] = lambda v: _z_scores(v, RESOURCE)
    variants["app_kpi_only"] = lambda v: _z_scores(v, APP_KPI)
    if ctx.has_logs:
        variants["most_logs"] = _most_logs
        variants["log_gap"] = _log_gap
        variants["log_restart_lines"] = _log_restart_lines
    if ctx.has_traces:
        variants["most_spans"] = _most_spans
    return variants


def custom(ctx):
    started = time.time()
    truth = core.load_truth(ctx)
    cids = sorted(truth)
    roots = [truth[c]["service"] for c in cids]
    counts = pd.Series(roots).value_counts()
    candidates = list(ctx.candidates)
    ever_root = sorted(set(roots))
    first_alpha = sorted(candidates)[0]
    result = {
        "cases": len(cids),
        "candidates": len(candidates),
        "distinct_root_services": len(ever_root),
        "never_root_services": sorted(set(candidates) - set(ever_root)),
        "top_root_service": [str(counts.index[0]), int(counts.iloc[0])],
        "share_most_frequent_root": float(counts.iloc[0] / len(cids)),
        "best_constant_top1_optimistic": float(counts.iloc[0] / len(cids)),
        "chance_top1": 1.0 / len(candidates),
        "chance_top1_ever_root_universe": 1.0 / len(ever_root),
        "alphabetical_top1": float(np.mean([r == first_alpha for r in roots])),
        "labels_used": "all labels of the dataset; no fitting; optimistic numbers are marked",
    }
    loo_hits = []
    for i, root in enumerate(roots):
        others = pd.Series(roots[:i] + roots[i + 1:]).value_counts()
        top = sorted(others[others == others.iloc[0]].index)[0] if len(others) else None
        loo_hits.append(top == root)
    result["leave_one_out_constant_top1"] = float(np.mean(loo_hits))
    result["candidate_universe_differs"] = len(ever_root) != len(candidates)

    index, views = core.open_dataset(ctx)
    restricted_all, restricted_loo, plain, outside = [], [], [], 0
    done = 0
    for view in views():
        if time.time() - started > CUSTOM_SECONDS:
            break
        scores = signals.metric_scores(view)
        view.release()
        label = truth[view.cid]["service"]
        plain.append(core.outcome(scores, candidates, label)["top1"])
        restricted_all.append(core.outcome(scores, ever_root, label)["top1"])
        others = sorted(set(roots[:cids.index(view.cid)] + roots[cids.index(view.cid) + 1:]))
        if label in others:
            restricted_loo.append(core.outcome(scores, others, label)["top1"])
        else:
            restricted_loo.append(0.0)
            outside += 1
        done += 1
    result["metric_max_z_scored_cases"] = done
    result["metric_max_z_top1_all_candidates"] = float(np.mean(plain)) if plain else None
    result["metric_max_z_top1_ever_root_set_OPTIMISTIC_BOUND"] = float(np.mean(restricted_all)) if restricted_all else None
    result["metric_max_z_top1_ever_root_set_leave_one_out"] = float(np.mean(restricted_loo)) if restricted_loo else None
    result["leave_one_out_root_not_in_other_cases"] = outside
    result["note"] = ("The ever-root restriction uses labels of all cases including the scored one, so it is an "
                      "optimistic bound. The leave-one-out number restricts to roots seen in the other cases.")
    return result
