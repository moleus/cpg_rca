"""Reconcile published simulations to the baseline and recompute each statistic."""

import argparse
import math
from collections import defaultdict
from pathlib import Path

from verify import read, tsv


def quantile(values, u):
    a = sorted(values)
    i = u * (len(a) - 1)
    j = int(i)
    return a[j] + (i - j) * (a[j + 1] - a[j])


def check(folder, source, sample=False):
    cohort = "past" if sample else "new"
    label = "sample" if sample else "new"

    data = {r["issue"]: r for r in read(source / f"{label}-placebo.csv")}
    if sample:
        from sample import ids

        assert set(ids()) == set(data)
    known = {
        r["issue"]: r
        for r in read(folder / f"{cohort}-ranks.csv")
        if r["scope"] == "all"
    }
    graph = {
        r["issue"]: r
        for r in read(folder / f"{cohort}-build.csv")
        if r["scope"] == "all"
    }
    records = defaultdict(dict)
    for r in tsv(source / f"{label}-placebo.tsv.gz"):
        k = r["issue"]
        mode = r["model"]
        draw = int(r["draw"])
        assert data[k]["digest"] == graph[k]["digest"]
        assert k not in records[mode, draw]
        records[mode, draw][k] = r
        roots = int(r["roots"])
        retained = int(r["retained"])
        rank = int(r["rank"])
        assert roots == int(data[k]["roots"]) and 0 <= retained <= roots
        assert int(r["unchanged"]) == (roots == retained)
        assert int(r["top10"]) == (0 < rank <= 10) and int(r["first"]) == (rank == 1)
        assert float(r["rr30"]) == (1 / rank if 0 < rank <= 30 else 0)
        assert int(r["reached"]) == (int(r["targets"]) > 0)
        if mode == "real":
            assert draw == 0 and retained == roots
            for x, y in [
                ("pool", "receiver_pool"),
                ("targets", "receiver_targets"),
                ("rank", "receiver"),
            ]:
                assert int(r[x]) == int(known[k][y])
        else:
            assert 0 < draw <= 199 and mode in ("local", "global")
            assert retained >= int(data[k]["forced" + mode.title()])
        a, b, c = (int(r[x]) for x in ("before", "tied", "correct"))
        assert a + b <= int(r["pool"]) and 0 <= c <= b and int(r["eligible"]) == (c > 0)
        for size in (10, 100):
            assert int(r[f"near{size}"]) == (c > 0 and a + b <= size)
            # Probability of no target among a consecutive sample without replacement.
            fail = 1.0
            for j in range(max(0, min(size - a, b))):
                fail *= max(0, (b - c - j) / (b - j))
            assert abs(float(r[f"fair{size}"]) - (1 - fail)) < 1e-10
    assert len(records) == 399 and all(
        rows.keys() == data.keys() for rows in records.values()
    )
    for z in read(source / f"{label}-placebo-summary.csv"):
        n = int(z["n"])
        m = z["metric"]
        assert n == len(data)

        def aggregate(pair, m=m, n=n):
            return sum(float(r[m]) for r in records[pair].values()) / (
                n if m == "rr30" else 1
            )

        observed = aggregate(("real", 0))
        draws = [aggregate((z["model"], j)) for j in range(1, 200)]
        assert int(z["at_least_real"]) == sum(x >= observed for x in draws)
        assert math.isclose(observed, float(z["real"]), abs_tol=1e-9)
        assert math.isclose(sum(draws) / 199, float(z["mean"]), abs_tol=1e-9)
        for name, u in [("lo", 0.025), ("median", 0.5), ("hi", 0.975)]:
            assert math.isclose(quantile(draws, u), float(z[name]), abs_tol=1e-9)
    print(
        "verified",
        len(data),
        "cases",
        len(data) * len(records),
        "observed and synthetic results",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--folder", type=Path, default=Path("results"))
    p.add_argument("--source", type=Path, default=Path("results"))
    p.add_argument("--sample", action="store_true")
    args = p.parse_args()
    check(args.folder, args.source, args.sample)
