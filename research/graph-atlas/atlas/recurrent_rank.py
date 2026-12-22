"""Contrast rank and data reachability with other reports in the same repository."""

import numpy as np

ARMS = ("base", "penalty", "reward", "rare_data", "combined", "shuffled", "remote", "remote_penalty")
UNIT = 1_000_000


def identity(name):
    path, tail = name.rsplit(":", 1)
    return path, tail.split(" ", 1)[1]


def cohort(index, evidence, ranks, eligible, remote, seeds):
    if not index or not index.keys() == evidence.keys() == ranks.keys() == eligible.keys() == remote.keys() == seeds.keys():
        raise ValueError("incomplete cohort")
    space = 1 + max(int(i.max()) for i in index.values())
    visits = np.zeros(space, dtype=np.int64)
    totals = np.zeros_like(visits)
    routes = np.zeros_like(visits)
    for k, ids in index.items():
        if ids.size == 0 or ids.ndim != 1 or ids.min() < 0:
            raise ValueError("candidate IDs")
        if any(a[k].shape != ids.shape for a in (evidence, ranks, eligible, remote)):
            raise ValueError("shapes")
        if any(a[k].dtype != bool for a in (evidence, eligible, remote)):
            raise ValueError("masks")
        if np.any(remote[k] & ~eligible[k]) or ranks[k].min() < 1 or ranks[k].max() > len(ids):
            raise ValueError("rank or mask")
        best = np.zeros(space, dtype=np.int64)
        np.maximum.at(best, ids, UNIT // (10 + ranks[k].astype(np.int64)))
        visits[np.unique(ids)] += 1
        totals += best
        routes[np.unique(ids[evidence[k]])] += 1
    for k, ids in index.items():
        base = ranks[k].astype(np.int64)
        best = np.zeros(space, dtype=np.int64)
        np.maximum.at(best, ids, UNIT // (10 + base))
        own = np.zeros(space, dtype=np.int64)
        own[ids[evidence[k]]] = 1
        count = visits[ids] - 1
        mean = (totals[ids] - best[ids]) // np.maximum(1, count)
        other = routes[ids] - own[ids]
        assert np.all((0 <= other) & (other <= count)) and np.all(mean >= 0)
        factor = UNIT + 10 * mean
        rare = (count > 0) & eligible[k] & evidence[k] & (other == 0)
        penalty = base * factor
        control = factor.copy()
        control[eligible[k]] = np.random.default_rng(seeds[k]).permutation(factor[eligible[k]])
        size = len(base)
        assert size < 1_000_000
        values = (
            -base,
            -penalty,
            -(base * UNIT * UNIT // factor),
            -base * (2 - rare),
            -penalty * (2 - rare),
            -base * control,
            -base + size * remote[k],
            -penalty + size * (2 * UNIT) * remote[k],
        )
        yield k, (count, mean, other, rare), dict(zip(ARMS, values, strict=True))
