"""Reproduce the fixed HTTP comparison in TRAIN.md. No raw span IDs in exported tables."""

from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import sys, math
from source import save, CODE, duckdb
from train_source import cases
from train_calls import CACHE
from transfer import winner, table, compare, metrics

DRAWS = 199
NAMES = (
    "duration residual marginal client gap client_residual volume requests post".split()
)


def q95(x):
    j = math.ceil(0.95 * len(x)) - 1
    return int(np.partition(x, j)[j]) if len(x) else 0


def score(a, b):
    if min(a["n"], b["n"]) < 20:
        return {}
    ratio = lambda m: max(0, (b[m] + 1) / (a[m] + 1) - 1)
    result = {k: ratio(k) for k in ("duration", "residual", "marginal")}
    if min(a["pairs"], b["pairs"]) >= 20:
        result.update({k: ratio(k) for k in ("client", "gap", "client_residual")})
    result.update(
        volume=abs(a["n"] - b["n"]) / math.sqrt(a["n"] + b["n"]),
        requests=b["n"],
        post=b["duration"],
    )
    return result


def permute(rng, dur, covered, op, draws, actual):
    if not draws:
        return np.empty(0)
    if not np.any(covered) or len(dur) < 20:
        return np.repeat(actual, draws)
    # Condition on handler operation within the same service and window.
    order = np.argsort(op, kind="stable")
    _, beg = np.unique(op[order], return_index=True)
    groups = [order[a:b] for a, b in zip(beg, [*beg[1:], len(op)]) if b - a > 1]
    groups = [g for g in groups if np.ptp(covered[g]) > 0]
    if not groups:
        return np.repeat(actual, draws)
    j = math.ceil(0.95 * len(dur)) - 1
    vals = []
    for start in range(0, draws, 20):
        n = min(20, draws - start)
        batch = np.broadcast_to(covered, (n, len(covered))).copy()
        for g in groups:
            batch[:, g] = rng.permuted(batch[:, g], axis=1)
        net = np.maximum(0, dur[None, :] - batch)
        net.partition(j, axis=1)
        vals.extend(net[:, j])
    return np.array(vals)


def measures(g, rng, draws):
    dur = g["inclusive_us"]
    cov = g["covered"]
    op = g["rpc"]
    if not len(dur):
        return dict(
            n=0,
            pairs=0,
            nested=0,
            duration=0,
            residual=0,
            marginal=0,
            client=0,
            gap=0,
            client_residual=0,
        ), np.zeros(draws)
    client = g["client_us"]
    valid = client >= 0
    values = dict(
        n=len(dur),
        pairs=int(valid.sum()),
        nested=int((cov > 0).sum()),
        duration=q95(dur),
        residual=q95(dur - cov),
        marginal=max(0, q95(dur) - q95(cov)),
        client=q95(client[valid]),
        gap=q95(np.maximum(0, client[valid] - dur[valid])),
        client_residual=q95(np.maximum(0, client[valid] - cov[valid])),
    )
    sims = permute(rng, dur, cov, op, draws, values["residual"])
    return values, sims


def predict(file):
    with duckdb.connect(config={"threads": 1}) as con:
        group = con.execute(
            """SELECT service,rpc,offset_us,inclusive_us,covered,coalesce(client_us,-1) AS client_us FROM read_parquet(?) ORDER BY service,offset_us,rpc,inclusive_us,covered,client_us""",
            [str(file)],
        ).fetchnumpy()
    services, begin = np.unique(group.pop("service"), return_index=True)
    rng = np.random.default_rng(20261219)
    rows = []
    details = []
    perm = defaultdict(list)
    for mode, shift, width in [
        ("base", 0, 300),
        ("short", 0, 180),
        ("early", 0, 60),
        ("immediate", 0, 15),
        ("sham", -320, 300),
    ]:
        models = {name: Counter() for name in NAMES}
        draws = DRAWS if mode == "base" else 0
        counts = Counter()
        for s, i, j in zip(services, begin, [*begin[1:], len(group["offset_us"])]):
            ts = group["offset_us"][i:j]
            lo, mid, hi = i + np.searchsorted(
                ts, np.array([shift - width, shift, shift + width]) * 1000000
            )
            a, pa = measures({name: x[lo:mid] for name, x in group.items()}, rng, draws)
            b, pb = measures({name: x[mid:hi] for name, x in group.items()}, rng, draws)
            for k, v in score(a, b).items():
                if v > 0:
                    models[k][s] = v
            if mode == "base":
                details.append(
                    dict(
                        service=s,
                        **{"before_" + k: v for k, v in a.items()},
                        **{"after_" + k: v for k, v in b.items()},
                    )
                )
                if min(a["n"], b["n"]) >= 20:
                    perm[s] = np.maximum(0, (pb + 1) / (pa + 1) - 1)
            counts[s] = min(a["n"], b["n"])
        rows.append((mode, models, counts))
    return rows, details, perm


def one(item):
    key, ds, target, fault, repeat, t, _, _, start, end = item
    pred, measures, sims = predict(CACHE / (key + ".parquet"))
    rows = []
    null = []
    for mode, methods, counts in pred:
        rows.append(
            dict(
                case=key,
                scenario=key.rsplit("_", 1)[0],
                dataset=ds,
                service=target,
                fault=fault,
                repeat=repeat,
                mode=mode,
                observed=len(counts),
                enough=sum(n >= 20 for n in counts.values()),
                target_min=counts[target],
                complete=int(t - 300 >= start and t + 299 <= end),
                **{m: winner(v, target) for m, v in methods.items()},
            )
        )
    for j in range(DRAWS):
        null.append(
            dict(
                case=key,
                draw=j,
                residual=winner({s: v[j] for s, v in sims.items()}, target),
            )
        )
    return rows, [dict(case=key, **x) for x in measures], null


def run():
    data = []
    features = []
    perms = []
    with ProcessPoolExecutor(2) as pool:
        for i, (r, p, n) in enumerate(pool.map(one, cases()), 1):
            data.extend(r)
            features.extend(p)
            perms.extend(n)
            if not i % 10:
                print(i, flush=True, file=sys.stderr)
    save("train_scores.csv", data)
    save("train_features.csv", features)
    save("train_null.csv", perms)


def report():
    pop = table(CODE / "train_scores.csv")
    null = table(CODE / "train_null.csv")
    for split in ["all", "RE2-TT", "RE3-TT"]:
        rows = [r for r in pop if split == "all" or r["dataset"] == split]
        base = [r for r in rows if r["mode"] == "base"]
        print(
            split,
            len(base),
            "scenarios",
            len(set(r["scenario"] for r in base)),
            "eligible targets",
            sum(int(r["target_min"]) >= 20 for r in base),
            "complete windows",
            sum(int(r["complete"]) for r in base),
        )
        print(
            "PRIMARY" if split == "all" else "secondary",
            "residual vs duration wins losses positive negative p",
            compare(base, "residual", "duration"),
        )
        print("method top1 top3 mrr missing")
        for k in NAMES:
            print(k, *metrics(base, k))
        for mode in ("short", "early", "immediate", "sham"):
            sub = [r for r in rows if r["mode"] == mode]
            print(mode, metrics(sub, "duration"), metrics(sub, "residual"))
        draws = defaultdict(list)
        keys = {x["case"] for x in base}
        for r in null:
            if r["case"] in keys:
                draws[int(r["draw"])].append(r)
        vals = [metrics(rs, "residual")[0] for rs in draws.values()]
        actual = metrics(base, "residual")[0]
        print(
            "shuffle observed / min / mean / max / upper p",
            actual,
            min(vals),
            round(float(np.mean(vals)), 2),
            max(vals),
            (1 + sum(v >= actual for v in vals)) / (1 + len(vals)),
        )
        if split != "all":
            for field in ("service", "fault"):
                for level in sorted(set(r[field] for r in base)):
                    part = [r for r in base if r[field] == level]
                    print(
                        level,
                        len(part),
                        "Top1 duration residual client gap",
                        *[
                            metrics(part, k)[0]
                            for k in ("duration", "residual", "client", "gap")
                        ],
                    )


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    report()
