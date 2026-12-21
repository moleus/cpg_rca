"""Measure changes in the availability of matched methods on the same reports."""

import csv
from collections import Counter

import numpy as np
from fourteenth_tables import BASE, populations, save, sign


def interval(effects, sizes):
    if not effects:
        return ("", "")
    projects = sorted(effects)
    rng = np.random.default_rng(20261221)
    n = len(projects)
    index = rng.integers(n, size=(20000, n))
    changes = np.array([effects[k] for k in projects])[index].sum(axis=1)
    sizes = np.array([sizes[k] for k in projects])[index].sum(axis=1)
    return np.round(np.percentile(100 * changes / sizes, [2.5, 97.5]), 3)


def main():
    with (BASE / "observations.csv").open() as f:
        rows = {r["issue"]: r for r in csv.DictReader(f)}
    result = []
    sets = populations()
    for cohort in (
        "full",
        "primary",
        "unique",
        "clean",
        "internal_clean",
        "full/non-Maven",
    ):
        for feature, variants in (
            ("anchors", ("first", "limit64", "limit128", "limit512", "uncapped")),
            ("stack", ("frames1", "frames5", "frames10")),
        ):
            for variant in variants:
                effects, sizes = Counter(), Counter()
                pairs = Counter()
                for key in sets[cohort]:
                    row = rows[key]
                    before = int(row[feature]) > 0
                    after = int(row[variant]) > 0
                    pairs[before, after] += 1
                    effects[row["repo"]] += after - before
                    sizes[row["repo"]] += 1
                lo, hi = interval(effects, sizes)
                n = sum(sizes.values())
                result.append(
                    {
                        "group": cohort,
                        "signal": feature,
                        "variant": variant,
                        "n": n,
                        "projects": len(sizes),
                        "before": pairs[1, 1] + pairs[1, 0],
                        "after": pairs[1, 1] + pairs[0, 1],
                        "lost": pairs[1, 0],
                        "gained": pairs[0, 1],
                        "delta_pp": round(sum(effects.values()) * 100 / n, 3),
                        "low_pp": lo,
                        "high_pp": hi,
                        "positive": sum(v > 0 for v in effects.values()),
                        "negative": sum(v < 0 for v in effects.values()),
                        "p_project": sign(effects),
                    }
                )
    save("retention", result)


if __name__ == "__main__":
    main()
