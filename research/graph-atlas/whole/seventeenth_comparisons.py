"""Descriptive controls only, calculated after the registered comparison."""

from fractions import Fraction
from math import comb

from fifteenth_verify import BASE, keyed, write

ROOT = BASE / "seventeenth"
ARMS = ("initialized", "fusion", "registered", "field", "dispatch", "clause", "union")


def chance(n, m, k):
    """At least one mapped target in k slots of a uniform permutation."""
    assert 0 <= m <= n and 0 <= k <= n
    return 1 - Fraction(comb(n - m, k), comb(n, k))


def baselines():
    cases = keyed(ROOT / "evaluation/cases.csv")
    flags = keyed(ROOT / "eligibility.csv")
    table = keyed(ROOT / "evaluation/summary.csv", "group", "model")
    ranks = keyed(ROOT / "evaluation/ranks.csv", "issue", "model")
    assert set(cases) == {k for k, r in flags.items() if int(r["primary"])}
    for group in ("primary", "unique", "outside"):
        subset = [r for r in cases.values() if group == "primary" or int(r[group])]
        assert subset
        for arm in (*ARMS, "uniform"):
            hits = {k: 0 for k in (1, 3, 10)}
            rr = 0
            for r in subset:
                n, m = int(r["pool"]), int(r["mapped"])
                assert n >= 30
                if arm == "uniform":
                    for k in hits:
                        hits[k] += chance(n, m, k)
                    # Verify cumulative probabilities by summing first-hit positions.
                    cumulative = 0
                    for k in range(1, 31):
                        prob = Fraction(comb(n - k, m - 1), comb(n, m)) if m else 0
                        rr += prob / k
                        cumulative += prob
                        if k in hits:
                            assert cumulative == chance(n, m, k)
                else:
                    pos = int(r[arm])
                    rec = ranks[r["issue"], arm]
                    assert int(rec["rank"]) == pos
                    if pos:
                        assert pos == int(rec["ahead"]) + int(rec["tied"])
                    for k in hits:
                        hits[k] += int(0 < pos <= k)
                    if 0 < pos <= 30:
                        rr += Fraction(1, pos)
            if arm != "uniform":
                assert hits[10] == int(table[group, arm]["hits"])
            yield dict(group=group, arm=arm, n=len(subset), **{
                "top" + str(k): round(float(v), 9) for k, v in hits.items()
            }, mrr30=round(float(rr / len(subset)), 9))


if __name__ == "__main__":
    assert __debug__
    write(ROOT / "comparisons.csv", list(baselines()))
