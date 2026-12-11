"""Tie-aware rank groups and metrics. A ranking is a list of tie groups; within a group the order is
uniformly random, so every metric is an exact expectation over random tie-breaking."""
from functools import lru_cache

import numpy as np
from scipy.special import gammaln


def groups(keys, gold_pos):
    """keys: list of float arrays (most significant first, higher is better); gold_pos: indices of gold
    candidates. Returns (r0, s0, g0, rl, sl, gl): start rank (1-based), size and gold count of the first
    and of the last tie group that holds a gold candidate."""
    n = len(keys[0])
    order = np.lexsort(tuple(-k for k in reversed(keys)))
    diff = np.zeros(n, bool)
    diff[0] = True
    for k in keys:
        ks = k[order]
        diff[1:] |= ks[1:] != ks[:-1]
    gid_sorted = np.cumsum(diff) - 1
    gid = np.empty(n, np.int64)
    gid[order] = gid_sorted
    counts = np.bincount(gid_sorted)
    starts = np.cumsum(counts) - counts + 1
    gg = gid[np.asarray(gold_pos)]
    a, z = gg.min(), gg.max()
    return (int(starts[a]), int(counts[a]), int((gg == a).sum()), int(starts[z]), int(counts[z]), int((gg == z).sum()))


def _logc(n, k):
    return gammaln(n + 1) - gammaln(k + 1) - gammaln(n - k + 1)


@lru_cache(maxsize=None)
def topk_first(r0, s0, g0, k):
    if r0 + s0 - 1 <= k:
        return 1.0
    if r0 > k:
        return 0.0
    m = k - r0 + 1
    if s0 - g0 < m:
        return 1.0
    return float(1.0 - np.exp(_logc(s0 - g0, m) - _logc(s0, m)))


@lru_cache(maxsize=None)
def mrr_first(r0, s0, g0):
    if s0 == 1:
        return 1.0 / r0
    j = np.arange(1, s0 - g0 + 2)
    p = np.exp(_logc(s0 - j, g0 - 1) - _logc(s0, g0))
    return float((p / (r0 + j - 1)).sum())


@lru_cache(maxsize=None)
def erank_first(r0, s0, g0):
    return r0 + (s0 + 1) / (g0 + 1) - 1


@lru_cache(maxsize=None)
def topk_all(rl, sl, gl, k):
    if rl + sl - 1 <= k:
        return 1.0
    if rl > k:
        return 0.0
    m = k - rl + 1
    if m < gl:
        return 0.0
    return float(np.exp(_logc(sl - gl, m - gl) - _logc(sl, m)))


METRIC_NAMES = ["top1", "top3", "top5", "top10", "mrr", "all3", "all5", "all10", "erank"]


def metric_vector(t):
    r0, s0, g0, rl, sl, gl = t
    return [topk_first(r0, s0, g0, 1), topk_first(r0, s0, g0, 3), topk_first(r0, s0, g0, 5), topk_first(r0, s0, g0, 10),
            mrr_first(r0, s0, g0), topk_all(rl, sl, gl, 3), topk_all(rl, sl, gl, 5), topk_all(rl, sl, gl, 10),
            erank_first(r0, s0, g0)]
