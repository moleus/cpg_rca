"""E26 (deep dive after E12/E17): is RE3 'code-level' accuracy a restart artifact?

Observation. In RE3 a shortcut that counts start-up log lines ranks the faulty
service first in 100% of the Online Boutique and Train Ticket cases. A code
fault is injected by deploying a new build, so the faulty service restarts.
Any method can then win by seeing the restart (new log templates, memory and
CPU jump, metric gap) without understanding the fault.

Question. What remains when the restart signature is removed, and which
signals do not depend on it?

Variants (all label-free)
  metric_max_z, log_template_z        reference
  restart_lines                       start-up lines that were rare before (the shortcut)
  novel_all                           count of new templates (E12 winner)
  novel_no_startup_regex              new templates, start-up-like text removed
  novel_after_burst_<W>               new templates after cutting W seconds of the service's
                                      log stream from its first start-up line (W = 20, 60)
  novel_error_after_burst_60          the same, error-like templates only
  template_z_after_burst_60           template rate change after the same cut
  metric_kpi_only                     latency, error, workload only (no cpu/mem jump of a new process)
  metric_kpi_after_60                 the same, post window (60,180): skip the restart transient
  blind_static / blind_trace          callers' evidence over the graph (E25); reads nothing of the candidate
custom(): label-using audit, no fitting: share of cases where the root emits a
start-up line after the boundary, and the mean number of OTHER services that do.
Support for 'restart artifact': the de-leaked log variants fall far below
novel_all. A signal that stays high is real evidence about the fault.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from research.lab import core, graphs, signals
from research.lab.exp import e25_missing_telemetry as e25

META = {"id": "e26", "title": "Restart leak in code-level fault benchmarks",
        "datasets": ["RE3-OB", "RE3-TT", "RE3-SS", "RE2-OB", "RE2-SS"], "baseline": "metric_max_z"}

STARTUP = re.compile(r"\bstart(ed|ing|up)?\b|listening on|tomcat|initializ|running on|grpc server|\bready\b|"
                     r"spring boot|booting|launch|profile|bean|servlet|jvm|version|loaded|registered|connect(ed|ing) to",
                     re.IGNORECASE)
STRICT = re.compile(r"\bstarted\b|\bstarting\b|listening on|Started .* in .* seconds|Tomcat started|server started|"
                    r"initializ|Running on|gRPC server|\bready\b", re.IGNORECASE)
_cache: dict = {}


def tables(view):
    key = (view.dataset, view.cid, view.shift)
    if key not in _cache:
        _cache.clear()
        logs = view.logs(-720, view.post[1])
        if len(logs):
            unique = pd.Series(logs.message.unique())
            keys = dict(zip(unique, unique.map(signals.template)))
            logs = logs.assign(key=logs.message.map(keys))
            logs = logs.assign(startup=logs.key.map(lambda k: bool(STRICT.search(k))),
                               startup_wide=logs.key.map(lambda k: bool(STARTUP.search(k))),
                               error=logs.key.map(lambda k: bool(signals.ERROR_WORDS.search(k))))
        _cache[key] = logs
    return _cache[key]


def first_startup(logs: pd.DataFrame) -> dict:
    """Per service: time of the first post-boundary start-up line whose template was rare before."""
    if not len(logs):
        return {}
    before = logs.loc[logs.t < 0].groupby(["service", "key"]).size()
    post = logs.loc[(logs.t >= 0) & logs.startup]
    result = {}
    for (service, key), group in post.groupby(["service", "key"]):
        if before.get((service, key), 0) <= 1:
            result[service] = min(result.get(service, np.inf), float(group.t.min()))
    return result


def restart_lines(view):
    logs = tables(view)
    if not len(logs):
        return {}
    before = logs.loc[logs.t < 0].groupby(["service", "key"]).size()
    post = logs.loc[(logs.t >= 0) & logs.startup]
    counts = {}
    for (service, key), size in post.groupby(["service", "key"]).size().items():
        if before.get((service, key), 0) <= 1:
            counts[service] = counts.get(service, 0) + int(size)
    return {s: float(counts.get(s, 0)) for s in logs.service.unique()}


def novel(view, mode="all", burst=None, errors=False):
    logs = tables(view)
    if not len(logs):
        return {}
    starts = first_startup(logs) if burst else {}
    result = {}
    for service, group in logs.groupby("service"):
        post = group.loc[group.t >= 0]
        if burst and service in starts:
            post = post.loc[(post.t < starts[service]) | (post.t >= starts[service] + burst)]
        if mode == "no_startup_regex":
            post = post.loc[~post.startup_wide]
        if errors:
            post = post.loc[post.error]
        seen = set(group.loc[group.t < 0, "key"])
        result[service] = float(len(set(post.key) - seen))
    return result


def template_z_after_burst(view, burst=60.0):
    logs = tables(view)
    if not len(logs):
        return {}
    starts = first_startup(logs)
    result = {}
    for service, group in logs.groupby("service"):
        pre = group.loc[(group.t >= view.pre[0]) & (group.t < 0)]
        post = group.loc[group.t >= 0]
        length = view.post[1]
        if service in starts:
            cut_end = min(starts[service] + burst, view.post[1])
            post = post.loc[(post.t < starts[service]) | (post.t >= cut_end)]
            length = max(view.post[1] - (cut_end - starts[service]), 1.0)
        a, b = pre.key.value_counts(), post.key.value_counts()
        keys = a.index.union(b.index)
        z = signals.poisson_z(a.reindex(keys, fill_value=0).to_numpy(float), b.reindex(keys, fill_value=0).to_numpy(float),
                              view.pre[1] - view.pre[0], length)
        result[service] = float(np.abs(z).max()) if len(keys) else 0.0
    return result


def build(ctx):
    kpi = ["latency-50", "latency-90", "error", "workload"]
    variants = {"metric_max_z": lambda v: signals.metric_scores(v),
                "metric_kpi_only": lambda v: signals.metric_scores(v, kinds=kpi),
                "metric_kpi_after_60": lambda v: signals.metric_scores(v, kinds=kpi, post=(60.0, 180.0))}
    if ctx.has_logs:
        variants.update({
            "log_template_z": lambda v: signals.log_scores(v),
            "restart_lines": restart_lines,
            "novel_all": lambda v: novel(v),
            "novel_no_startup_regex": lambda v: novel(v, mode="no_startup_regex"),
            "novel_after_burst_20": lambda v: novel(v, burst=20.0),
            "novel_after_burst_60": lambda v: novel(v, burst=60.0),
            "novel_error_after_burst_60": lambda v: novel(v, burst=60.0, errors=True),
            "template_z_after_burst_60": template_z_after_burst})
    static = graphs.static_graph(ctx.system)
    if static:
        variants["blind_static"] = lambda v: e25.blind(v, static)
        if ctx.has_logs:
            variants["blind_log_static"] = lambda v: e25.blind(v, static, "log")
    if ctx.has_traces:
        variants["blind_trace"] = lambda v: e25.blind(v, e25.evidence(v)["trace_graph"])
        variants["blind_span_trace"] = lambda v: e25.blind(v, e25.evidence(v)["trace_graph"], "span")
    return variants


def custom(ctx):
    if not ctx.has_logs:
        return {"skipped": "no logs"}
    truth = core.load_truth(ctx)
    index, views = core.open_dataset(ctx)
    root_restarts, others, delays = 0, [], []
    for view in views():
        starts = first_startup(tables(view))
        root = truth[view.cid]["service"]
        root_restarts += int(root in starts)
        if root in starts:
            delays.append(starts[root])
        others.append(len([s for s in starts if s != root]))
        view.release()
    return {"audit": "labels are used to count, nothing is fitted", "cases": len(others),
            "root_emits_startup_line_after_boundary": root_restarts,
            "mean_other_services_with_startup_line": round(float(np.mean(others)), 3),
            "median_seconds_from_boundary_to_root_startup_line": float(np.median(delays)) if delays else None}
