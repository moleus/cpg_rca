"""Frozen 90-second comparison. Calibrate only on control windows in RE2."""

import csv
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import math
from pathlib import Path
import sys

CODE = Path(__file__).resolve().parent
NAMES = ["mean", "linked_mean", "mass", "p95", "linked_p95"]


def observe(job):
    from source import duckdb
    from train_calls import CACHE
    from transfer import winner

    item, file = job
    k, ds, target, _, _, t, _, _, start, end = item
    assert start <= t - 285 and end >= t + 90 - 1
    with duckdb.connect(config={"threads": 1}) as con:
        # Client work from the raw parquet, without any trace or span fields.
        # Calculate the raw handler controls independently too.
        base = """WITH buckets AS (
            SELECT lower(serviceName) AS service,
              startTime - CAST($t AS BIGINT)*1000000 AS stamp,
              duration AS d,operationName IN ('GET','POST','PUT','DELETE','PATCH','HEAD','OPTIONS') AS client
            FROM read_parquet($raw)
            WHERE duration>=0 AND length(serviceName)>0
              AND (regexp_matches(operationName,'^(GET|HEAD|PUT|POST|DELETE|PATCH|OPTIONS) /')
               OR operationName IN ('GET','POST','PUT','DELETE','PATCH','HEAD','OPTIONS'))
        ), staged AS (
            SELECT *,CASE WHEN stamp < -195000000 THEN 0
                          WHEN stamp < -105000000 THEN 1
                          WHEN stamp < 0 THEN 2 ELSE 3 END AS period
            FROM buckets WHERE stamp>=-285000000 AND stamp<90000000
              AND (stamp< -105000000 OR stamp>= -90000000)
        )
        SELECT service,period,count(*) FILTER(NOT client),
               avg(d) FILTER(NOT client),quantile_disc(d,0.95) FILTER(NOT client),
               sum(CASE WHEN client THEN -d ELSE d END)
        FROM staged GROUP BY 1,2 HAVING count(*) FILTER(NOT client)>=20"""
        scores = defaultdict(dict)
        for s, w, n, avg, p95, diff in con.execute(
            base, {"t": t, "raw": str(file)}
        ).fetchall():
            scores[s, w].update(mean=avg, p95=p95, mass=max(0, diff / n))
        query = """SELECT service, CASE WHEN offset_us < -195000000 THEN 0
                          WHEN offset_us < -105000000 THEN 1
                          WHEN offset_us < 0 THEN 2 ELSE 3 END AS period,
            avg(inclusive_us-covered),quantile_disc(inclusive_us-covered,0.95)
            FROM read_parquet(?) WHERE offset_us>=-285000000 AND offset_us<90000000
              AND (offset_us< -105000000 OR offset_us>= -90000000)
            GROUP BY 1,2 HAVING count(*)>=20"""
        for s, w, avg, p95 in con.execute(
            query, [str(CACHE / (k + ".parquet"))]
        ).fetchall():
            scores[s, w].update(linked_mean=avg, linked_p95=p95)
    output = []
    for field in NAMES:
        row = dict(case=k, dataset=ds, scenario=k.rsplit("_", 1)[0], stat=field)
        for i, prefix in [(0, "control"), (2, "event")]:
            vals = {}
            for s, w in scores:
                if w != i:
                    continue
                a = scores[s, w].get(field)
                b = scores.get((s, w + 1), {}).get(field)
                if a is not None and b is not None:
                    vals[s] = max(0, (b + 1) / (a + 1) - 1)
            row[prefix] = max(vals.values(), default=0)
            row[prefix + "_services"] = len(vals)
            if i == 2:
                row["rank"] = winner(vals, target)
        output.append(row)
    return output


def run():
    from train_source import cases, paths
    from source import save

    files = paths()
    with ProcessPoolExecutor(2) as pool:
        rows = [
            r
            for group in pool.map(observe, [(c, files[c[0]]) for c in cases()])
            for r in group
        ]
    save("alarm.csv", rows)


def report():
    with (CODE / "alarm.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 600
    for ds in ["RE2-TT", "RE3-TT"]:
        print(
            ds,
            "stat rule threshold background_alerts event_alerts correct wrong unfiltered_top1 event_gt_control",
        )
        for field in NAMES:
            vals = [r for r in rows if r["stat"] == field]
            neg = sorted(float(r["control"]) for r in vals if r["dataset"] == "RE2-TT")
            assert len(neg) == 90
            calibration = neg[math.ceil(0.95 * (len(neg) + 1)) - 1]
            data = [r for r in vals if r["dataset"] == ds]
            for name, t in [("double", 1), ("calibrated", calibration)]:
                selected = [r for r in data if float(r["event"]) > t]
                correct = sum(int(r["rank"]) == 1 for r in selected)
                print(
                    field,
                    name,
                    round(t, 4),
                    sum(float(r["control"]) > t for r in data),
                    len(selected),
                    correct,
                    len(selected) - correct,
                    sum(int(r["rank"]) == 1 for r in data),
                    sum(float(r["event"]) > float(r["control"]) for r in data),
                )


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    report()
