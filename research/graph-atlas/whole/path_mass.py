"""Full-pool scores from PathMass credits, without target or issue inputs."""

import numpy as np

CHANNELS = ("exact", "wide", "call")
PRIMARY = "agreement"


def worst(x):
    return len(x) - np.searchsorted(np.sort(x), x)


def rank(base, eligible, credits):
    base = np.asarray(base, dtype=float)
    eligible = np.asarray(eligible)
    if base.ndim != 1 or not base.size or not np.isfinite(base).all():
        raise ValueError("incomplete scores")
    if eligible.dtype != bool or eligible.shape != base.shape or set(credits) != set(CHANNELS):
        raise ValueError("eligibility or channels")
    prior = 1 / (10 + worst(base))
    signal = {}
    for key in CHANNELS:
        q = np.asarray(credits[key])
        if q.shape != base.shape or q.dtype.kind not in "iu" or np.any(q < 0) or np.any(q > 10**10):
            raise ValueError("invalid credit")
        x = np.where(eligible, q, 0)
        signal[key] = (x > 0) / (10 + worst(x))
    data = np.maximum(signal["exact"], signal["wide"])
    signal["data"] = data
    signal[PRIMARY] = np.sqrt(data * signal["call"])
    return {key: prior + bonus / 2 for key, bonus in signal.items()}
