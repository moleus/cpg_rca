"""Audit the RPC status result on the raw Parquet without reading request IDs."""

import sys
from collections import Counter
from source import cases, CODE, paths, save, duckdb
from transfer import winner, table, metrics

SQL = """
WITH clients AS (
 SELECT CASE WHEN serviceName='frontendservice' THEN 'frontend' ELSE lower(serviceName) END AS src,
   lower(regexp_extract(operationName, 'hipstershop[.]([a-zA-Z0-9]+)/', 1)) AS dst,
   methodName AS rpc,coalesce(statusCode,0)>0 AS failed,
   startTime-CAST($inj AS BIGINT)*1000000 AS dt,duration
 FROM read_parquet($input)
 WHERE methodName IS NOT NULL AND duration>=0
)
SELECT src,dst,rpc,dt>=0 AS side,count(*),sum(failed::int),quantile_disc(duration,.95)
FROM clients WHERE src<>dst AND length(dst)>0 AND dt>=-300000000 AND dt<300000000
GROUP BY ALL ORDER BY 1,2,3,4
"""


def statuses(con, path, t):
    counts = {}
    for s, d, rpc, post, n, bad, p95 in con.execute(
        SQL, {"input": str(path), "inj": t}
    ).fetchall():
        counts.setdefault((s, d, rpc), [(0, 0, 0), (0, 0, 0)])[post] = (n, bad, p95)
    by_error = Counter()
    by_post = Counter()
    by_delay = Counter()
    by_sender = Counter()
    totals = Counter()
    for (s, d, rpc), ((u, a, x), (v, b, y)) in counts.items():
        score = max(0, b - a) * max(0, b / max(v, 1) - a / max(u, 1))
        by_error[d] = max(by_error[d], score)
        by_sender[s] = max(by_sender[s], score)
        by_post[d] = max(by_post[d], b)
        totals["client_calls"] += v
        totals["before_errors"] += a
        totals["after_errors"] += b
        if min(u, v) >= 20:
            by_delay[d] = max(by_delay[d], (y + 1) / (x + 1) - 1)
    return dict(totals), dict(
        errors=by_error, raw_count=by_post, delay=by_delay, reporter=by_sender
    )


def run():
    data = []
    files = paths("traces")
    with duckdb.connect(config={"threads": 2}) as con:
        for case, ds, label, _, _, t, *rest in cases():
            meta, models = statuses(con, files[case], t)
            data.append(
                dict(
                    case=case,
                    dataset=ds,
                    **meta,
                    **{m: winner(v, label) for m, v in models.items()},
                    winning_calls=sum(v > 0 for v in models["errors"].values()),
                )
            )
    save("direct.csv", data)


def report():
    dynamic = {r["case"]: r for r in table(CODE / "dynamic.csv") if r["mode"] == "base"}
    for ds in ["RE3-OB", "RE2-OB"]:
        rows = [r for r in table(CODE / "direct.csv") if r["dataset"] == ds]
        print(ds, len(rows), "no span IDs or link fields")
        for k in ["errors", "raw_count", "delay", "reporter"]:
            print(k, metrics(rows, k))
        print(
            "ranks changed on removal of duplicate screening",
            [
                (k, sum(dynamic[r["case"]][v] != r[k] for r in rows))
                for k, v in [("errors", "client_error"), ("delay", "client_latency")]
            ],
        )


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    report()
