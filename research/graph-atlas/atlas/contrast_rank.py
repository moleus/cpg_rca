"""Direct competition for observed data and call evidence on full method lists."""

import numpy as np

from whole.path_mass import CHANNELS, rank, worst


def preferred(signal):
    selected = (signal > 0) & (signal == signal.max())
    if selected.sum() != 1:
        selected.fill(False)
    return selected


def orders(base_ranks, eligible, credits):
    base = np.asarray(base_ranks)
    allowed = np.asarray(eligible)
    if base.ndim != 1 or not base.size or base.dtype.kind != "i":
        raise ValueError("signed integer ranks required")
    if np.any((base <= 0) | (base > base.size)) or not np.array_equal(worst(-base), base):
        raise ValueError("invalid tie ranks")
    baseline = -base.astype(np.int64)
    half = rank(baseline, allowed, credits)["agreement"]
    data = {}
    for channel in CHANNELS:
        q = np.where(allowed, credits[channel], 0).astype(np.float64)
        data[channel] = q / max(1.0, q.sum())
    exact, wide, call = (data[key] for key in ("exact", "wide", "call"))
    floor = 1.0 / max(1, int(allowed.sum()))
    source = preferred(exact / np.sqrt(wide + floor))
    via_call = preferred(call / np.sqrt(exact + wide + floor))
    direct = preferred(exact) | preferred(call)
    selected = {
        "direct": direct,
        "source": source,
        "call": via_call,
        "contrast": source | via_call,
    }
    prior = 1.0 / (10 + base.astype(float))
    outputs = {"base": baseline, "half": half, "full": prior + 2.0 * (half - prior)}
    outputs.update({name: baseline + base.size * gate for name, gate in selected.items()})
    return outputs
