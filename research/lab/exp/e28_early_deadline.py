"""E28 (deep dive after E16/E18): does a graph help in the first seconds?

Observation. With 180 s of data after the boundary the plain metric score is
right in about 90% of cases; with 30 s it is right in 50-70%. Early on, the
faulty service has few samples, while its callers may already show errors.

Question. At a short deadline D, does caller-side evidence over the graph add
to the own-metric score?

Variants, for D in {15, 30, 60, 180} seconds (post = (0, D)):
  m_<D>            metric_max_z with the short post window (baseline at each D; META baseline is m_180)
  frontier_<D>     own z, minus the largest z among callees (static graph)
  blind_<D>        callers' evidence only (E25), static graph
  mix_<D>          own z + blind z (sum of rank-normalized scores), static graph
  mix_<D>_rl1..2   wrong-link control of mix
  mixtrace_<D>     mix with the pre-window trace graph (when traces exist)
The metric table needs 5 samples per side, so D=15 keeps 15 one-second samples.
Support: mix_<D> above m_<D> at small D and the control not above m_<D>.
"""
from __future__ import annotations

from research.lab import graphs, signals
from research.lab.exp import e25_missing_telemetry as e25

META = {"id": "e28", "title": "Early deadline: own metrics plus caller evidence",
        "datasets": ["RE1-OB", "RE1-TT", "RE2-OB", "RE2-TT", "RE3-OB", "RE3-TT"], "baseline": "m_180"}


class Short:
    """The same view with a shorter post window."""

    def __init__(self, view, deadline):
        self._view = view
        for name in ("dataset", "system", "candidates", "shift", "has_logs", "has_traces", "pre"):
            setattr(self, name, getattr(view, name))
        self.cid = f"{view.cid}-d{deadline}"
        self.post = (0.0, float(deadline))
        self.logs, self.metrics, self.traces = view.logs, view.metrics, view.traces


def mix(view, graph):
    own = e25.evidence(view)["all"]
    other = e25.blind(view, graph)
    a = signals.rank_normalize(own, view.candidates)
    b = signals.rank_normalize({k: v for k, v in other.items() if v > 0}, view.candidates)
    return {name: a[name] + b[name] for name in view.candidates}


def frontier(view, graph):
    own = e25.evidence(view)["all"]
    return {s: max(0.0, z - max((own.get(c, 0.0) for c in graph.get(s, {}) if c != s), default=0.0)) + 1e-6 * z
            for s, z in own.items()}


def build(ctx):
    static = graphs.static_graph(ctx.system)
    variants = {}
    for deadline in (15, 30, 60, 180):
        variants[f"m_{deadline}"] = lambda v, d=deadline: e25.evidence(Short(v, d))["all"]
        if static:
            variants[f"frontier_{deadline}"] = lambda v, d=deadline: frontier(Short(v, d), static)
            variants[f"blind_{deadline}"] = lambda v, d=deadline: e25.blind(Short(v, d), static)
            variants[f"mix_{deadline}"] = lambda v, d=deadline: mix(Short(v, d), static)
            for seed in (1, 2):
                variants[f"mix_{deadline}_rl{seed}"] = lambda v, d=deadline, k=seed: mix(
                    Short(v, d), graphs.relabel(static, v.candidates, k))
        if ctx.has_traces:
            variants[f"mixtrace_{deadline}"] = lambda v, d=deadline: mix(
                Short(v, d), e25.evidence(Short(v, d))["trace_graph"])
    return variants
