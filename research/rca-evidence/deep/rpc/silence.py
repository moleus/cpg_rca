"""Use start counts alone from raw Train Ticket HTTP handler rows."""

import sys
from concurrent.futures import ProcessPoolExecutor
from collections import defaultdict
from bisect import bisect_left
from source import save, CODE, duckdb
from train_source import cases, paths
from transfer import table, winner


def measure(job):
    item, file = job
    k, ds, target, fault, repeat, t, *_ = item
    with duckdb.connect(config={"threads": 1}) as con:
        data = con.execute(
            """SELECT lower(serviceName),startTime-CAST($t AS BIGINT)*1000000 AS ts
          FROM read_parquet($file) WHERE regexp_matches(operationName,'^(GET|HEAD|PUT|POST|DELETE|PATCH|OPTIONS) /')
          AND startTime>=(CAST($t AS BIGINT)-270)*1000000 AND startTime<(CAST($t AS BIGINT)+90)*1000000
          AND length(serviceName)>0 ORDER BY 1,2""",
            dict(t=t, file=str(file)),
        ).fetchall()
    by = defaultdict(list)
    for service, ts in data:
        by[service].append(ts)
    results = []
    for shift in [0, -180]:
        for offset, width in [(30, 45), (15, 45), (45, 45), (0, 90)]:
            for minimum in [5, 20]:
                gone = {}
                drop = {}
                n = 0
                pre = post = 0
                for service, ts in by.items():

                    def count(start):
                        return bisect_left(ts, (start + width) * 1000000) - bisect_left(
                            ts, start * 1000000
                        )

                    a = count(shift - width)
                    b = count(shift + offset)
                    if service == target:
                        pre, post = a, b
                    if a >= minimum:
                        n += 1
                        if not b:
                            gone[service] = 1
                        if a > b:
                            drop[service] = (a + 1) / (b + 1)
                results.append(
                    dict(
                        case=k,
                        dataset=ds,
                        scenario=k.rsplit("_", 1)[0],
                        shift=shift,
                        offset=offset,
                        width=width,
                        minimum=minimum,
                        active=n,
                        missing=len(gone),
                        declining=len(drop),
                        pre=pre,
                        post=post,
                        gone=winner(gone, target),
                        drop=winner(drop, target),
                    )
                )
    return results


def run():
    f = paths()
    with ProcessPoolExecutor(2) as pool:
        out = [
            r
            for group in pool.map(measure, [(c, f[c[0]]) for c in cases()])
            for r in group
        ]
    save("silence.csv", out)


def report():
    data = table(CODE / "silence.csv")
    assert len(data) == 120 * 16
    for ds in ["RE3-TT", "RE2-TT"]:
        print(
            ds,
            "shift start width min active_services missing_services runs_with_missing target_active target_gone top1_gone top1_drop",
        )
        d = defaultdict(list)
        for r in data:
            if r["dataset"] == ds:
                d[
                    tuple(int(r[k]) for k in ["shift", "offset", "width", "minimum"])
                ].append(r)
        for key, rows in d.items():
            print(
                *key,
                sum(int(r["active"]) for r in rows),
                sum(int(r["missing"]) for r in rows),
                sum(int(r["missing"]) > 0 for r in rows),
                sum(int(r["pre"]) >= key[-1] for r in rows),
                sum(int(r["gone"]) > 0 for r in rows),
                sum(r["gone"] == "1" for r in rows),
                sum(r["drop"] == "1" for r in rows),
            )


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    report()
