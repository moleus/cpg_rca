"""When does the RE3-TT symptom become visible on two independent clocks?"""

import statistics as st
from collections import Counter
import sys
from train_source import cases
from train_calls import CACHE
from transfer import table
from source import save, CODE, get, duckdb
from eval.rca_rank import ERROR, FRAME


def run():
    manifest = {r["path"].split("/")[0]: r for r in table(CODE / "all_logs.csv")}
    output = []
    with duckdb.connect(config={"threads": 2}) as con:
        for k, ds, target, fault, repeat, t, *_ in cases():
            if ds != "RE3-TT":
                continue
            meta = manifest[k]
            logs = get(meta["path"], meta["sha256"], meta["bytes"])[0]
            counters = {i: Counter() for i in range(-300, 300, 15)}
            for dt, s, m, n in con.execute(
                """SELECT floor((timestamp-?)/15)*15 AS dt,container_name,coalesce(message,''),count(*)
                FROM read_parquet(?) WHERE timestamp>=? AND timestamp<? GROUP BY ALL""",
                [t, str(logs), t - 300, t + 300],
            ).fetchall():
                if s:
                    c = counters[int(dt)]
                    c["logs"] += n
                    c["errors"] += n * bool(ERROR.search(m) or FRAME.search(m))
                    c["stacks"] += n * bool(FRAME.search(m))
                    c["target_stacks"] += n * bool(FRAME.search(m) and s == target)
            for dt, n, a, b, p in con.execute(
                """SELECT floor(offset_us/15000000)*15 AS dt, count(*), avg(inclusive_us),avg(inclusive_us-covered),max(inclusive_us)
                    FROM read_parquet(?) WHERE service=? AND offset_us>=-300000000 AND offset_us<300000000 GROUP BY ALL""",
                [str(CACHE / (k + ".parquet")), target],
            ).fetchall():
                counters[int(dt)].update(n=n, duration=a, residual=b, maximum=p)
            for dt, c in counters.items():
                output.append(
                    dict(
                        case=k,
                        service=target,
                        offset=dt,
                        **{
                            tag: c[tag]
                            for tag in "logs errors stacks target_stacks n duration residual maximum".split()
                        },
                    )
                )
    save("symptom.csv", output)


def report():
    rows = table(CODE / "symptom.csv")
    assert len(rows) == 30 * 40
    base = {r["case"]: r for r in table(CODE / "all_cases.csv")}
    first = []
    for k in sorted({r["case"] for r in rows}):
        rr = [r for r in rows if r["case"] == k and int(r["offset"]) >= 0]
        assert sum(int(r["stacks"]) for r in rr) == int(base[k]["stack_after"])
        assert sum(int(r["errors"]) for r in rr) == int(base[k]["error_after"])
        first.append(next((int(r["offset"]) for r in rr if int(r["stacks"])), None))
    print("first 15s bin with stack (all services)", Counter(first))
    print(
        "stack records at target / total",
        sum(int(r["target_stacks"]) for r in rows),
        sum(int(r["stacks"]) for r in rows),
    )
    for service in sorted({r["service"] for r in rows}):
        print(
            service,
            "start, active, median request count, median of means (ms, when active), errors, stacks, target stacks",
        )
        for dt in range(-60, 210, 15):
            rr = [r for r in rows if int(r["offset"]) == dt and r["service"] == service]
            values = [float(r["duration"]) for r in rr if int(r["n"])]
            print(
                dt,
                len(values),
                st.median(int(r["n"]) for r in rr),
                round(st.median(values) / 1000, 3) if values else "-",
                *[
                    sum(int(r[tag]) for r in rr)
                    for tag in ["errors", "stacks", "target_stacks"]
                ],
            )


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    report()
