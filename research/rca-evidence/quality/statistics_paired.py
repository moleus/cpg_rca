"""Paired, stratified group bootstrap and exact sign flips of group differences."""

import math
from collections import Counter
from common import grouped


def sign(values):
    if all(abs(x) <= 1 for x in values):
        # Equivalent to flipping each discordant pair separately.
        n = sum(abs(x) for x in values)
        smaller = (n - abs(sum(values))) // 2
        return min(
            1.0, (2 * sum(math.comb(n, i) for i in range(smaller + 1))) / (1 << n)
        )
    counts = Counter({0: 1})
    for x in values:
        if not x:
            continue
        d = Counter()
        for v, n in counts.items():
            d[v + x] += n
            d[v - x] += n
        counts = d
    return sum(n for v, n in counts.items() if abs(v) >= abs(sum(values))) / sum(
        counts.values()
    )


def interval(rows, score, level, strata, draws=20000):
    import numpy as np

    # Stratification fixes the number of clusters of each source, not their sizes.
    rng = np.random.default_rng(20261219)
    size = np.zeros(draws)
    diff = np.zeros(draws)
    for _, part in sorted(grouped(rows, strata).items()):
        g = grouped(part, level)
        blocks = np.array(
            [(len(rr), sum(score(r) for r in rr)) for _, rr in sorted(g.items())]
        )
        if len(blocks) > 400:
            # At the issue level every cluster has size one, draw category totals.
            assert np.all(blocks[:, 0] == 1)
            vals, counts = np.unique(blocks[:, 1], return_counts=True)
            diff += (
                rng.multinomial(len(blocks), counts / len(blocks), size=draws) @ vals
            )
            size += len(blocks)
        else:
            samples = rng.multinomial(
                len(blocks), [1.0 / len(blocks)] * len(blocks), size=draws
            )
            diff += samples @ blocks[:, 1]
            size += samples @ blocks[:, 0]
    return [round(float(x), 3) for x in np.percentile(100 * diff / size, [2.5, 97.5])]


def stats(rows, a, b, cut=1, level="scenario", strata="dataset", ci=True):
    def hit(r, t):
        return int(0 < int(r[t]) <= cut)

    def score(r):
        return hit(r, b) - hit(r, a)

    vals = [score(r) for r in rows]
    groups = grouped(rows, level)
    changes = [sum(score(r) for r in rr) for rr in groups.values()]
    left, right = interval(rows, score, level, strata) if ci else ("", "")
    return dict(
        n=len(rows),
        groups=len(groups),
        a=a,
        b=b,
        cut=cut,
        hits_a=sum(hit(r, a) for r in rows),
        hits_b=sum(hit(r, b) for r in rows),
        gain=vals.count(1),
        loss=vals.count(-1),
        delta_pp=round(100 * sum(vals) / len(rows), 3),
        lo_pp=left,
        hi_pp=right,
        positive=sum(x > 0 for x in changes),
        negative=sum(x < 0 for x in changes),
        p=f"{sign(changes):.9g}",
    )
