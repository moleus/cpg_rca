"""Statistics for rare hits: a project effect on discordant pairs and the tail of the reading depth."""

import numpy as np
from scipy import stats
from scipy.special import betaln

MISS = 10 ** 6


def hierarchical(wins, losses, grid=300):
    """Discordant pairs per project: w ~ Binomial(w + l, t), t ~ Beta(m k, (1 - m) k), flat prior on m, log-uniform prior on k.

    Returns the posterior mean of m, its 95% interval and P(m > 0.5). m is the chance that the first method wins when the two differ.
    """
    w, n = np.asarray(wins, float), np.asarray(wins, float) + np.asarray(losses, float)
    w, n = w[n > 0], n[n > 0]
    m = np.linspace(0.002, 0.998, grid)
    k = np.geomspace(1, 500, 60)
    mm, kk = np.meshgrid(m, k, indexing="ij")
    a, b = mm * kk, (1 - mm) * kk
    ll = sum(betaln(a + x, b + y - x) - betaln(a, b) for x, y in zip(w, n))
    p = np.exp(ll - ll.max()).sum(1)
    p /= p.sum()
    c = p.cumsum()
    return dict(mean=float((m * p).sum()), low=float(m[np.searchsorted(c, 0.025)]), high=float(m[min(np.searchsorted(c, 0.975), grid - 1)]),
                p_better=float(p[m > 0.5].sum()))


def depth(ranks, cap):
    """Methods an engineer reads before the first true one. A miss costs the whole project."""
    r = np.asarray(ranks, float)
    return np.where(r >= MISS, cap, np.minimum(r, cap))


def tail(x, threshold):
    """Peaks over threshold on log depth: generalized Pareto shape and scale, share above the threshold."""
    y = np.log(x[x > threshold] / threshold)
    if len(y) < 20:
        return dict(share=float((x > threshold).mean()), n=len(y))
    shape, _, scale = stats.genpareto.fit(y, floc=0)
    return dict(share=float((x > threshold).mean()), shape=float(shape), scale=float(scale), n=len(y))


def return_level(x, one_in):
    """Depth exceeded in one of `one_in` incidents."""
    return float(np.quantile(x, 1 - 1 / one_in))


def compare_depth(xa, xb, project, levels=(2, 5, 10, 20), draws=2000, seed=0):
    """Ratio of return levels, first over second, with a bootstrap over projects and reports."""
    names = np.unique(project)
    index = [np.flatnonzero(project == n) for n in names]
    rng = np.random.default_rng(seed)
    out = {}
    for q in levels:
        base = return_level(xa, q) / return_level(xb, q)
        ratio = []
        for _ in range(draws):
            idx = np.concatenate([rng.choice(index[i], len(index[i])) for i in rng.integers(0, len(names), len(names))])
            ratio.append(return_level(xa[idx], q) / return_level(xb[idx], q))
        out[q] = (return_level(xa, q), return_level(xb, q), base, float(np.quantile(ratio, 0.025)), float(np.quantile(ratio, 0.975)))
    return out


if __name__ == "__main__":
    rng = np.random.default_rng(1)
    n = rng.poisson(3, 30)
    print(hierarchical(rng.binomial(n, 0.5), n - rng.binomial(n, 0.5) * 0), hierarchical(rng.binomial(n, 0.75), n - 0))
