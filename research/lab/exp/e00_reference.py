"""E00 reference signals: one modality each, and a plain fusion.

Every other experiment compares against these rows on the same windows.
"""
from research.lab import signals

META = {"id": "e00", "title": "Reference single-modality rankings",
        "datasets": ["RE1-OB", "RE1-SS", "RE1-TT", "RE2-OB", "RE2-SS", "RE2-TT", "RE3-OB", "RE3-SS", "RE3-TT"],
        "baseline": "metric_max_z"}


def build(ctx):
    variants = {
        "metric_max_z": lambda v: signals.metric_scores(v),
        "metric_max_z_mean": lambda v: signals.metric_scores(v, stat="mean"),
        "metric_no_resource": lambda v: signals.metric_scores(v, kinds=["latency-50", "latency-90", "error", "workload"]),
        "metric_resource_only": lambda v: signals.metric_scores(v, kinds=["cpu", "mem", "diskio", "socket"]),
    }
    if ctx.has_logs:
        variants["log_template_z"] = lambda v: signals.log_scores(v)
        variants["log_template_l2"] = lambda v: signals.log_scores(v, how="l2")
        variants["log_error_z"] = lambda v: signals.log_scores(v, errors_only=True)
        variants["log_raw_text_z"] = lambda v: signals.log_scores(v, key=lambda m: m[:200])
    if ctx.has_traces:
        variants["trace_latency"] = lambda v: signals.trace_scores(v, what="latency")
        variants["trace_error"] = lambda v: signals.trace_scores(v, what="error")
        variants["trace_count"] = lambda v: signals.trace_scores(v, what="count")
    if ctx.has_logs:
        def fused(v):
            channels = [signals.metric_scores(v), signals.log_scores(v)]
            if ctx.has_traces:
                channels.append(signals.trace_scores(v, what="latency"))
            return signals.rrf(channels, v.candidates)
        variants["rrf_all"] = fused
    return variants
