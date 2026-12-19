"""Client RPC measurements vs corrections from linked parent and child spans."""

import sys, math, hashlib
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from source import cases, CODE, save, duckdb
from spans import CACHE
from transfer import metrics, compare, winner, table

DRAWS = 199


def quantile(x):
    return (
        int(
            np.partition(x, int(math.ceil(0.95 * len(x))) - 1)[
                int(math.ceil(0.95 * len(x))) - 1
            ]
        )
        if len(x)
        else 0
    )


def measures(group, draws, rng):
    # The independent unit is a single emitting RPC method in one incident window.
    n = len(group["failed"])
    dur = group["inclusive_us"]
    failed = group["failed"]
    child = group["child_error"]
    covered = group["covered"]
    valid = group["linked"]
    assert np.all((covered == 0) | valid)
    plain = quantile(dur)
    own = quantile(np.maximum(0, dur - covered))
    counts = dict(
        n=n,
        bad=int(failed.sum()),
        terminal=int((failed & ~child).sum()),
        server=int(valid.sum()),
        nested=int((group["nested"] > 0).sum()),
        p95=plain,
        own=own,
    )
    sims = [(counts["terminal"], own)] * draws
    if n and draws and ((covered > 0).any() or child.any()):
        # Preserve missing servers, and the joint assignment of duration and status.
        indexes = np.flatnonzero(valid)
        sims = []
        for _ in range(draws):
            ix = np.arange(n)
            ix[indexes] = rng.permutation(indexes)
            sims.append(
                (
                    int((failed & ~child[ix]).sum()),
                    quantile(np.maximum(0, dur - covered[ix])),
                )
            )
    return counts, sims


def scores(a, b, errors="bad", latency="p95"):
    dn = max(0, b[errors] - a[errors])
    rate = lambda x: x[errors] / max(x["n"], 1)
    status = dn * max(0, rate(b) - rate(a))
    delay = (
        max(0, (b[latency] + 1) / (a[latency] + 1) - 1)
        if min(a["n"], b["n"]) >= 20
        else 0
    )
    return status, delay


def fallback(left, right):
    return left if any(x > 0 for x in left.values()) else right


def data(con, key):
    result = con.execute(
        """SELECT offset_us, inclusive_us,failed,server_us is not null as linked,nested,child_error,covered,
    dense_rank() OVER(ORDER BY src,dst,rpc) AS rg,src,dst,rpc FROM read_parquet(?) ORDER BY rg,offset_us,inclusive_us,failed,covered,child_error,linked,nested""",
        [str(CACHE / (key + ".parquet"))],
    ).fetchnumpy()
    ids = result.pop("rg")
    labels = [result.pop(k) for k in ("src", "dst", "rpc")]
    keys, begin = np.unique(ids, return_index=True)
    for i, j in zip(begin, [*begin[1:], len(ids)]):
        yield tuple(x[i] for x in labels), {k: v[i:j] for k, v in result.items()}


def one(item):
    key, ds, target, fault, repeat, t, *_ = item
    with duckdb.connect(config={"threads": 1}) as con:
        events = list(data(con, key))
    rng = np.random.default_rng(int(hashlib.sha256(key.encode()).hexdigest()[:12], 16))
    out = []
    details = []
    perm = []
    for mode, shift, width in [
        ("base", 0, 300),
        ("short", 0, 180),
        ("early", 0, 60),
        ("immediate", 0, 15),
        ("sham", -320, 300),
    ]:
        draws = DRAWS if mode == "base" else 0
        methods = {
            k: Counter()
            for k in [
                "client_error",
                "client_latency",
                "origin_error",
                "origin_latency",
                "terminal_error",
                "exclusive_time",
                "only_post",
                "post_latency",
                "freq_drop",
                "rpc_count",
            ]
        }
        null = [(Counter(), Counter()) for _ in range(draws)]
        totals = Counter()
        for (src, dst, rpc), g in events:
            values = []
            perms = []
            for j, lower in enumerate((shift - width, shift)):
                lo, hi = np.searchsorted(
                    g["offset_us"], np.array([lower, lower + width]) * 1000000
                )
                v, q = measures({a: b[lo:hi] for a, b in g.items()}, draws, rng)
                values.append(v)
                perms.append(q)
            a, b = values
            if mode == "base":
                details.append(
                    dict(
                        case=key,
                        src=src,
                        dst=dst,
                        rpc=rpc,
                        **{"before_" + k: v for k, v in a.items()},
                        **{"after_" + k: v for k, v in b.items()},
                    )
                )
            for k in ("n", "bad", "terminal", "server", "nested"):
                totals[k] += b[k]
            plain, delay = scores(a, b)
            actual, local = scores(a, b, "terminal", "own")
            for name, d, v in [
                ("client_error", dst, plain),
                ("client_latency", dst, delay),
                ("origin_error", src, plain),
                ("origin_latency", src, delay),
                ("terminal_error", dst, actual),
                ("exclusive_time", dst, local),
                ("only_post", dst, b["bad"]),
                ("post_latency", dst, b["p95"] if b["n"] >= 20 else 0),
                ("freq_drop", dst, max(0, 1 - b["n"] / a["n"]) if a["n"] >= 20 else 0),
                (
                    "rpc_count",
                    dst,
                    abs(a["n"] - b["n"]) / math.sqrt(max(1, a["n"] + b["n"])),
                ),
            ]:
                if v > 0:
                    methods[name][d] = max(methods[name][d], v)
            for across, (q0, q1) in enumerate(zip(*perms)):
                status, lag = scores(
                    dict(n=a["n"], bad=q0[0], p95=q0[1]),
                    dict(n=b["n"], bad=q1[0], p95=q1[1]),
                )
                status_votes, latency_votes = null[across]
                status_votes[dst] = max(status_votes[dst], status)
                latency_votes[dst] = max(latency_votes[dst], lag)
        for tag, lhs, rhs in [
            ("plain", "client_error", "client_latency"),
            ("linked", "terminal_error", "exclusive_time"),
            ("origin", "origin_error", "origin_latency"),
            ("time_only_change", "client_error", "exclusive_time"),
            ("error_only_change", "terminal_error", "client_latency"),
        ]:
            methods[tag] = fallback(methods[lhs], methods[rhs])
        if mode == "base":
            for j, (s, d) in enumerate(null):
                perm.append(
                    dict(
                        case=key,
                        draw=j,
                        linked=winner(fallback(s, d), target),
                        exclusive_time=winner(d, target),
                        terminal_error=winner(s, target),
                    )
                )
        out.append(
            dict(
                case=key,
                scenario=key.rsplit("_", 1)[0],
                dataset=ds,
                service=target,
                fault=fault,
                repeat=repeat,
                mode=mode,
                **dict(totals),
                uses_error=int(bool(methods["client_error"])),
                uses_error_linked=int(bool(methods["terminal_error"])),
                **{name: winner(score, target) for name, score in methods.items()},
            )
        )
    return out, details, perm


def verify_edges(details):
    # Co-occurrence in the window, not a join with the log event.
    observed = {(x["case"], x["src"], x["dst"], x["rpc"]): x for x in details}
    rows = []
    for r in table(CODE / "edges.csv"):
        k = (r["case"], r["emitter"], r["dest"], r["rpc"].split(".")[-1])
        x = observed.get(k, Counter())
        rows.append(
            dict(
                case=k[0],
                src=k[1],
                dst=k[2],
                rpc=k[3],
                before=x["before_n"],
                after=x["after_n"],
                fail_before=x["before_bad"],
                fail_after=x["after_bad"],
                linked=x["after_server"],
            )
        )
    save("edge_check.csv", rows)


def run():
    results = []
    by_rpc = []
    draws = []
    with ProcessPoolExecutor(2) as pool:
        for i, (r, p, n) in enumerate(pool.map(one, cases()), 1):
            results.extend(r)
            by_rpc.extend(p)
            draws.extend(n)
            if not i % 10:
                print(i, flush=True, file=sys.stderr)
    save("dynamic.csv", results)
    save("by_rpc.csv", by_rpc)
    save("null.csv", draws)
    verify_edges(by_rpc)


def summary():
    all_results = table(CODE / "dynamic.csv")
    all_null = table(CODE / "null.csv")
    source = {r["case"]: r for r in table(CODE / "base.csv")}
    for dataset in ["RE2-OB", "RE3-OB"]:
        rows = [
            {**r, **{k: source[r["case"]][k] for k in ["scope", "proto", "logs"]}}
            for r in all_results
            if r["dataset"] == dataset and r["mode"] == "base"
        ]
        print(
            dataset,
            len(rows),
            "post-injection",
            [
                (k, sum(int(r[k]) for r in rows))
                for k in (
                    "n",
                    "bad",
                    "terminal",
                    "server",
                    "nested",
                    "uses_error",
                    "uses_error_linked",
                )
            ],
        )
        print("method top1 top3 mrr missing")
        for method in list(rows[0])[list(rows[0]).index("client_error") :]:
            print(method, *metrics(rows, method))
        for x, y in [
            ("linked", "plain"),
            ("terminal_error", "client_error"),
            ("exclusive_time", "client_latency"),
            ("plain", "scope"),
        ]:
            print("comparison", x, y, compare(rows, x, y))
        for fault in sorted(set(r["fault"] for r in rows)):
            part = [r for r in rows if r["fault"] == fault]
            print(
                fault,
                len(part),
                "Top-1 scope plain linked error p95",
                *[
                    metrics(part, m)[0]
                    for m in [
                        "scope",
                        "plain",
                        "linked",
                        "client_error",
                        "client_latency",
                    ]
                ],
            )
        for mode in ("short", "early", "immediate", "sham"):
            part = [
                r for r in all_results if r["dataset"] == dataset and r["mode"] == mode
            ]
            print(mode, "plain linked", metrics(part, "plain"), metrics(part, "linked"))
        sample = defaultdict(list)
        for r in all_null:
            if source[r["case"]]["dataset"] == dataset:
                sample[int(r["draw"])].append(r)
        for name in ["linked", "exclusive_time", "terminal_error"]:
            sims = [metrics(x, name)[0] for x in sample.values()]
            print(
                "shuffle",
                name,
                "observed, min, mean, max, upper-tail probability",
                metrics(rows, name)[0],
                min(sims),
                round(float(np.mean(sims)), 2),
                max(sims),
                (1 + sum(s >= metrics(rows, name)[0] for s in sims)) / (1 + len(sims)),
            )
        edges = [
            e
            for e in table(CODE / "edge_check.csv")
            if source[e["case"]]["dataset"] == dataset
        ]
        targets = [e for e in edges if e["dst"] == source[e["case"]]["service"]]
        for name, part in [("all", edges), ("correct", targets)]:
            print(
                "static candidates",
                name,
                "all, observed pre, observed post, failed post, linked post",
                len(part),
                *[
                    sum(int(e[k]) > 0 for e in part)
                    for k in ["before", "after", "fail_after", "linked"]
                ],
            )


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    summary()
