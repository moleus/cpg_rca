"""Paired whole-cluster intervals, held-out calibration and nested policy checks."""
from functools import lru_cache

import numpy as np

from inputs import require

DRAWS = 10_000
SEED = 20261231
THRESHOLDS = (np.inf, 1., .5, 0.)  # descending for conservative ties


@lru_cache(None)
def bootstrap_counts(g):
    # Row t contains the multiplicity of each whole group in replicate t.
    idx = np.random.default_rng(SEED).integers(g, size=(DRAWS, g))
    counts = np.zeros_like(idx)
    np.add.at(counts, (np.arange(DRAWS)[:, None], idx), 1)
    return counts


def group_sums(values, ids, n_groups):
    out = np.zeros((n_groups, *values.shape[1:]), dtype=values.dtype)
    np.add.at(out, ids, values)
    return out


def describe(labels, deltas):
    """All contrasts share resamples and denominators, including hit and cost."""
    names, ids, n = np.unique(labels, return_inverse=True, return_counts=True)
    g = len(n)
    require(g > 1, 'Need at least two groups')
    values = np.column_stack(list(deltas.values()))
    sums = group_sums(values, ids, g)
    weights = bootstrap_counts(g)
    samples = (weights @ sums) / (weights @ n)[:, None]
    low, high = np.quantile(samples, [.025, .975], axis=0)
    omit = (sums.sum(axis=0) - sums) / (n.sum() - n[:, None])
    for i, metric in enumerate(deltas):
        x = sums[:, i]
        yield dict(metric=metric, delta=values[:, i].mean(), low=low[i], high=high[i],
                   groups=g, macro=np.mean(x / n), positive=(x > 0).sum(),
                   negative=(x < 0).sum(), zero=(x == 0).sum(),
                   omit_min=omit[:, i].min(), omit_max=omit[:, i].max())


def cells(ids, seen, values):
    """Project or family by observed flag, columns ordered [absent flag, present flag]."""
    return group_sums(values, 2 * ids + seen.astype(int), 2 * (ids.max() + 1)).reshape(-1, 2)


def calibrate(labels, seen, hits):
    """OOF probabilities are training-only stratum rates, not ranker confidences."""
    names, ids, sizes = np.unique(labels, return_inverse=True, return_counts=True)
    n = cells(ids, seen, np.ones(len(ids), int))
    train = n.sum(0) - n
    require(np.all(train > 0), 'Insufficient calibration support')
    y0 = cells(ids, seen, hits['flat'])
    p0 = (y0.sum(0) - y0) / train
    for policy, hit in hits.items():
        y = cells(ids, seen, hit)
        p = (y.sum(0) - y) / train
        marginal = (y.sum() - y.sum(1)) / (sizes.sum() - sizes)
        brier = (y * (1 - p)**2 + (n - y) * p**2).sum(1) / sizes
        ref = (y.sum(1) * (1 - marginal)**2 + (sizes - y.sum(1)) * marginal**2) / sizes
        prediction = 100 * (p * n).sum(1) / sizes
        actual = 100 * y.sum(1) / sizes
        exp_delta = 100 * ((p - p0) * n).sum(1) / sizes
        delta = 100 * (y - y0).sum(1) / sizes
        for i, name in enumerate(names):
            yield dict(policy=policy, group=name, n=sizes[i], observed=n[i, 1],
                       pred_pct=prediction[i], actual_pct=actual[i],
                       pred_vs_flat_pp=exp_delta[i], actual_vs_flat_pp=delta[i],
                       brier=brier[i], marginal_brier=ref[i])


def fit_rules(savings, train):
    """Return one pair of actions for each threshold. No held-out labels enter fit."""
    x = savings[train]
    take_full = np.zeros((len(THRESHOLDS), 2), bool)
    for j in (0, 1):
        v = x[:, j][np.isfinite(x[:, j])]
        if len(v) >= 2:
            mean = np.mean(v)
            se = np.std(v, ddof=1) / np.sqrt(len(v))
            for i, t in enumerate(THRESHOLDS[1:], 1):
                take_full[i, j] = mean > t * se + 1e-12
    return take_full


def tune(savings, n, gain, outer_train):
    """One inner validation group at a time, equal group weight, flat loss cancels."""
    scores = np.zeros(len(THRESHOLDS))
    for j in outer_train:
        candidates = fit_rules(savings, outer_train[outer_train != j])
        scores += (candidates @ gain[j]) / n[j].sum()
    return int(np.flatnonzero(scores >= scores.max() - 1e-12)[0])


def nested(labels, seen, flat_loss, full_loss):
    names, ids = np.unique(labels, return_inverse=True)
    n = cells(ids, seen, np.ones(len(ids), int))
    gain = cells(ids, seen, flat_loss - full_loss)
    savings = np.divide(gain, n, where=n > 0, out=np.full(n.shape, np.nan))
    choice = np.zeros_like(seen, dtype=bool)
    folds = []
    for i, name in enumerate(names):
        train = np.flatnonzero(names != name)
        t = tune(savings, n, gain, train)
        take = fit_rules(savings, train)[t]
        test = ids == i
        choice[test] = take[seen[test].astype(int)]
        folds.append(dict(group=name, n=n[i].sum(), t=str(THRESHOLDS[t]),
                          full_unobserved=int(take[0]), full_observed=int(take[1])))
    return choice, folds
