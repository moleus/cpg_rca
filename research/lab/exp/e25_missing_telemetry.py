"""E25 (deep dive after E08): locate a service whose own telemetry is missing.

Scenario. The faulty service reports nothing: the pod is dead, the agent is
down, or the service was never instrumented. Every method that ranks services by
their own signals puts it last. Its callers still see the fault. A dependency
graph says which silent service the anomalous callers have in common.

Blind evidence for a candidate s (no telemetry of s is read):
    blind(s) = max over callers c of s of
               max(0, z_prop(c) - max over the other callees t of c of z_all(t))
z_prop = latency/error/workload z of the caller; z_all = any metric z of t.
A caller that is anomalous, with no other anomalous dependency, blames s.
Variants replace z_prop(c) by the caller's error-log z, or by the shift of the
caller's client spans toward s (when the caller exports client spans).

Part 1, build(): label-free rankers on the unmodified data
  metric_max_z          baseline (uses own telemetry)
  blind_<g>             blind evidence only, graph g in {static, trace}
  blind_<g>_rl1..3      wrong-link controls;  blind_<g>_rev  wrong direction
  blind_log_<g>, blind_span_<g>   other caller-side evidence
  fallback_<g>          own z when the service reports metrics after the boundary,
                        else blind evidence; equal to the baseline on full data
Part 2, custom(): oracle masking. The scorer hides the telemetry of the TRUE
root (metrics, logs, its spans) and re-runs the rankers. Labels are used only to
build the scenario and to score, never to fit. Reported per graph: Top-1/Top-3
of metric_max_z, blind, fallback and controls under masking.
Support: under masking, fallback_static is far above the baseline and above
the wrong-link controls; on full data fallback equals the baseline.
"""
from __future__ import annotations

import numpy as np

from research.lab import core, graphs, signals

META = {"id": "e25", "title": "Locate a service without its own telemetry",
        "datasets": ["RE1-OB", "RE1-TT", "RE2-OB", "RE2-TT", "RE3-OB", "RE3-TT"], "baseline": "metric_max_z"}

PROP = ["latency-50", "latency-90", "error", "workload"]


class Masked:
    """A view without the telemetry of one service."""

    def __init__(self, view, service):
        self._view, self._service = view, service
        for name in ("cid", "dataset", "system", "candidates", "shift", "has_logs", "has_traces", "pre", "post"):
            setattr(self, name, getattr(view, name))
        self.cid = f"{view.cid}-masked"

    def metrics(self, lo=None, hi=None):
        frame = self._view.metrics(lo, hi)
        return frame.drop(columns=[c for c in frame.columns if c.rpartition("_")[0] == self._service])

    def logs(self, lo=None, hi=None):
        frame = self._view.logs(lo, hi)
        return frame.loc[frame.service != self._service] if len(frame) else frame

    def traces(self, lo=None, hi=None):
        frame = self._view.traces(lo, hi)
        return frame.loc[frame.service != self._service] if len(frame) else frame

    def release(self):
        self._view.release()


_cache: dict = {}


def evidence(view):
    key = (view.dataset, view.cid, view.shift)
    if key not in _cache:
        _cache.clear()
        table = signals.metric_table(view).dropna(subset=["z"])
        item = {"all": table.groupby("service")["z"].max().to_dict(),
                "prop": table.loc[table.kind.isin(PROP)].groupby("service")["z"].max().to_dict(),
                "reporting": set(table.loc[table.n_post >= 5, "service"]),
                "log": signals.log_scores(view, errors_only=True) if view.has_logs else {},
                "span": {}, "trace_graph": {}}
        if view.has_traces:
            item["trace_graph"] = graphs.trace_graph(view)
            edges = graphs.trace_edges(view.traces(view.pre[0], view.post[1]), view.candidates)
            if len(edges):
                edges = edges.assign(late=edges.t >= 0, logd=np.log1p(edges.duration.astype(float)),
                                     bad=signals.is_error_status(edges.status))
                for (caller, callee), group in edges.groupby(["caller", "callee"]):
                    a, b = group.loc[~group.late], group.loc[group.late]
                    if len(a) < 5 or len(b) < 5:
                        continue
                    latency = abs(b.logd.median() - a.logd.median()) / max(signals.robust_sigma(a.logd.to_numpy()), 0.05)
                    p0, p1 = a.bad.mean(), b.bad.mean()
                    pooled = (p0 * len(a) + p1 * len(b)) / (len(a) + len(b))
                    error = abs(p1 - p0) / np.sqrt(max(pooled * (1 - pooled), 1e-4) * (1 / len(a) + 1 / len(b)))
                    item["span"][(caller, callee)] = float(max(latency, error))
        _cache[key] = item
    return _cache[key]


def blind(view, graph, source="prop"):
    data = evidence(view)
    callers = graphs.reverse(graph)
    result = {}
    for service in view.candidates:
        best = 0.0
        for caller in callers.get(service, {}):
            if caller == service:
                continue
            if source == "span":
                value = data["span"].get((caller, service), 0.0)
            else:
                value = data[source].get(caller, 0.0)
                other = max((data["all"].get(t, 0.0) for t in graph.get(caller, {}) if t not in (service, caller)),
                            default=0.0)
                value = max(0.0, value - other)
            best = max(best, value)
        if service in callers:
            result[service] = best
    return result


def fallback(view, graph):
    data = evidence(view)
    scores = dict(data["all"])
    for service, value in blind(view, graph).items():
        if service not in data["reporting"]:
            scores[service] = value
    return scores


def rankers(ctx):
    variants = {"metric_max_z": lambda v: evidence(v)["all"]}
    static = graphs.static_graph(ctx.system)
    sources = {}
    if static:
        sources["static"] = lambda v: static
    if ctx.has_traces:
        sources["trace"] = lambda v: evidence(v)["trace_graph"]
    for name, source in sources.items():
        variants[f"blind_{name}"] = lambda v, s=source: blind(v, s(v))
        variants[f"blind_{name}_rev"] = lambda v, s=source: blind(v, graphs.reverse(s(v)))
        variants[f"fallback_{name}"] = lambda v, s=source: fallback(v, s(v))
        for seed in (1, 2, 3):
            variants[f"blind_{name}_rl{seed}"] = lambda v, s=source, k=seed: blind(
                v, graphs.relabel(s(v), v.candidates, k))
            variants[f"fallback_{name}_rl{seed}"] = lambda v, s=source, k=seed: fallback(
                v, graphs.relabel(s(v), v.candidates, k))
        if ctx.has_logs:
            variants[f"blind_log_{name}"] = lambda v, s=source: blind(v, s(v), "log")
        if ctx.has_traces:
            variants[f"blind_span_{name}"] = lambda v, s=source: blind(v, s(v), "span")
    return variants


def build(ctx):
    return rankers(ctx)


def custom(ctx):
    truth = core.load_truth(ctx)
    index, views = core.open_dataset(ctx)
    variants = rankers(ctx)
    static = graphs.static_graph(ctx.system) or {}
    in_static = graphs.nodes_of(static)
    callers_static = graphs.reverse(static)
    rows = {name: [] for name in variants}
    stats = {"cases": 0, "root_in_static_graph": 0, "root_has_static_caller": 0, "root_has_trace_caller": 0}
    for view in views():
        root = truth[view.cid]["service"]
        masked = Masked(view, root)
        stats["cases"] += 1
        stats["root_in_static_graph"] += int(root in in_static)
        stats["root_has_static_caller"] += int(bool(callers_static.get(root)))
        if ctx.has_traces:
            stats["root_has_trace_caller"] += int(bool(graphs.reverse(evidence(masked)["trace_graph"]).get(root)))
        for name, function in variants.items():
            try:
                scores = function(masked)
            except Exception:
                scores = {}
            rows[name].append(core.outcome(scores, view.candidates, root))
        view.release()
    table = {name: {"top1": round(float(np.mean([o["top1"] for o in outcomes])), 4),
                    "top3": round(float(np.mean([o["top3"] for o in outcomes])), 4),
                    "mrr": round(float(np.mean([o["rr"] for o in outcomes])), 4)}
             for name, outcomes in rows.items()}
    return {"scenario": "telemetry of the true root is hidden (metrics, logs, its own spans); labels build the "
                        "scenario and score it, nothing is fitted",
            "chance_top1": round(1 / len(ctx.candidates), 4), "stats": stats, "masked": table}
