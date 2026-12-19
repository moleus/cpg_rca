"""Partial observation and clock uncertainty after the primary test."""

import sys, math
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from source import save, CODE, duckdb
from train_calls import CACHE
from train_source import cases
from transfer import winner, table, metrics, compare

DRAWS = 50
NAMES = ("full", "linked", "full_avg", "linked_avg")


def groups(file):
    with duckdb.connect(config={"threads": 1}) as con:
        v = con.execute(
            """SELECT service,offset_us,inclusive_us,covered FROM read_parquet(?) ORDER BY service,offset_us,inclusive_us,covered""",
            [str(file)],
        ).fetchnumpy()
    services, begin = np.unique(v.pop("service"), return_index=True)
    return {
        s: tuple(v[k][i:j] for k in ("offset_us", "inclusive_us", "covered"))
        for s, i, j in zip(services, begin, [*begin[1:], len(v["covered"])])
    }


def values(d, c):
    j = math.ceil(0.95 * len(d)) - 1
    v = d - c
    return np.array([np.partition(d, j)[j], np.partition(v, j)[j], d.mean(), v.mean()])


def score(d, c):
    if min(map(len, d)) < 20:
        return np.zeros(4)
    a = values(d[0], c[0])
    b = values(d[1], c[1])
    return np.maximum(0, (b + 1) / (a + 1) - 1)


def window(g, shift, width):
    ts, d, c = g
    lo, mid, hi = np.searchsorted(
        ts, np.array([shift - width, shift, shift + width]) * 1000000
    )
    return (d[lo:mid], d[mid:hi]), (c[lo:mid], c[mid:hi])


def evaluate(x, target):
    return {
        k: winner({name: float(v[i]) for name, v in x.items()}, target)
        for i, k in enumerate(NAMES)
    }


def measure(item):
    key, ds, target, *rest = item
    meta = dict(case=key, dataset=ds, scenario=key.rsplit("_", 1)[0])
    data = groups(CACHE / (key + ".parquet"))
    rng = np.random.default_rng(20261219)
    stages = []
    search = {k: np.zeros(4) for k in data}
    for t in range(-120, 121, 30):
        result = {k: score(*window(g, t, 180)) for k, g in data.items()}
        for k, r in result.items():
            search[k] = np.maximum(search[k], r)
        stages.append(
            {**meta, "mode": "shift" + str(t), "draw": 0, **evaluate(result, target)}
        )
    stages.append({**meta, "mode": "search", "draw": 0, **evaluate(search, target)})
    full = {k: window(g, 0, 300) for k, g in data.items()}
    stages.append(
        {
            **meta,
            "mode": "clean",
            "draw": 0,
            **evaluate({k: score(*g) for k, g in full.items()}, target),
        }
    )
    for j in range(DRAWS):
        by = defaultdict(dict)
        for k, (duration, cov) in full.items():
            keep = [rng.random(len(x)) for x in duration]
            linked = [rng.random(len(x)) for x in duration]
            for pct in [25, 10, 5, 1]:
                masks = [u < pct / 100 for u in keep]
                by["retain" + str(pct)][k] = score(
                    [x[m] for x, m in zip(duration, masks)],
                    [x[m] for x, m in zip(cov, masks)],
                )
            for pct in [25, 50, 75, 90]:
                by["drop" + str(pct)][k] = score(
                    duration,
                    [np.where(u < pct / 100, 0, x) for u, x in zip(linked, cov)],
                )
        for label, result in by.items():
            stages.append(
                {**meta, "mode": label, "draw": j, **evaluate(result, target)}
            )
    return stages


def run():
    data = []
    with ProcessPoolExecutor(2) as pool:
        for i, rs in enumerate(pool.map(measure, cases()), 1):
            data.extend(rs)
            if i % 10 == 0:
                print(i, file=sys.stderr, flush=True)
    save("sampling.csv", data)


def report():
    data = table(CODE / "sampling.csv")
    timing = {r["case"]: r for r in table(CODE / "timing.csv")}
    for r in data:
        if r["mode"] == "clean":
            for tag, control in zip(
                NAMES, ["base", "linked", "base_avg", "linked_avg"]
            ):
                assert r[tag] == timing[r["case"]][control], (r, tag)
    for ds in ("all", "RE2-TT", "RE3-TT"):
        by = defaultdict(lambda: defaultdict(list))
        for r in data:
            if ds == "all" or ds == r["dataset"]:
                by[r["mode"]][r["draw"]].append(r)
        print(ds, "Mean Top-1 then mean missing in", *NAMES)
        for mode, draws in by.items():
            scores = np.array(
                [[metrics(rs, k) for k in NAMES] for rs in draws.values()]
            )
            print(
                mode,
                *[round(float(x), 2) for x in scores[:, :, 0].mean(axis=0)],
                "|",
                *[round(float(x), 2) for x in scores[:, :, 3].mean(axis=0)],
            )
        if ds == "all":
            ordered = sorted(
                timing.values(),
                key=lambda x: int(x["multiple"]) / max(1, int(x["children"])),
            )
            for i in range(0, 120, 40):
                part = ordered[i : i + 40]
                level = [int(x["multiple"]) / max(1, int(x["children"])) for x in part]
                print(
                    "tertile (min, max)",
                    round(min(level), 4),
                    round(max(level), 4),
                    "linked vs time",
                    metrics(part, "linked")[0],
                    metrics(part, "time")[0],
                    compare(part, "linked", "time"),
                )


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    report()
