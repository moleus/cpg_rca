"""Cross-channel checks and a trace-derived oracle. No request IDs leave memory."""

import sys
from pathlib import Path
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import read, write, grouped, ROOT
from all_services import files, inventory
from source import duckdb, paths
from train_source import paths as trainpaths

DIR = ROOT / "rpc"


def measure(job):
    item, file, tr = job
    k, ds, target, _, _, t, *_ = item
    with duckdb.connect(config={"threads": 1}) as con:
        # Match only complete textual trace IDs of the same case, with or without UUID hyphens.
        ids = con.execute(
            r"""WITH candidates AS (
          SELECT unnest(regexp_extract_all(lower(message),
            '\b(?:[a-f0-9]{32}|[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12})\b')) AS v
          FROM read_parquet($file)
          WHERE timestamp>=CAST($t AS BIGINT)-300 AND timestamp<CAST($t AS BIGINT)+300
        ), keyed AS (SELECT replace(v,'-','') AS id, count(*) AS n FROM candidates GROUP BY 1),
        ids AS (SELECT DISTINCT lower(traceID) AS z FROM read_parquet($tr) WHERE traceID IS NOT NULL)
        SELECT count(*), coalesce(sum(n),0),count(z),coalesce(sum(n) FILTER(z IS NOT NULL),0)
        FROM keyed LEFT JOIN ids ON id=z""",
            dict(file=str(file), tr=str(tr), t=t),
        ).fetchone()
        row = dict(
            case=k,
            dataset=ds,
            distinct_tokens=ids[0],
            tokens=ids[1],
            distinct_matches=ids[2],
            matches=ids[3],
        )
        if not ds.endswith("OB"):
            return row, None
        logs = Counter(
            dict(
                con.execute(
                    """SELECT timestamp,count(*) FROM read_parquet($file)
             WHERE container_name='frontend' AND message='request started'
             AND timestamp>=CAST($t AS BIGINT)-300 AND timestamp<CAST($t AS BIGINT)+300
             GROUP BY timestamp""",
                    dict(file=str(file), t=t),
                ).fetchall()
            )
        )
        times = con.execute(
            """SELECT startTime,duration FROM read_parquet($tr)
           WHERE lower(serviceName) in ('frontend','frontendservice') AND operationName='frontend'
           AND startTime>=(CAST($t AS BIGINT)-310)*1000000 AND startTime<(CAST($t AS BIGINT)+310)*1000000
           AND duration>=0 ORDER BY startTime,duration""",
            dict(t=t, tr=str(tr)),
        ).fetchall()
        counts = Counter(a // 1000000 for a, b in times)
        timeline = range(t - 300, t + 300)
        pairs = {
            shift: sum(min(logs[x], counts[x + shift]) for x in timeline)
            for shift in range(-10, 11)
        }
        best = max(pairs, key=lambda z: (pairs[z], -abs(z)))
        # Retain exact true start/end matches, then hide them from the FIFO ranker.
        # Ties are forced by timestamp resolution. Stable sort favours FIFO when ends tie.
        active = [(a, b) for a, b in times if t - 300 <= a // 1000000 < t + 300]
        ends = [a + b for a, b in active]
        finished = sorted(range(len(active)), key=ends.__getitem__)
        start_count = Counter(a for a, b in active)
        end_count = Counter(ends)
        fifo = sum(i == j for i, j in enumerate(finished))
        p = dict(
            case=k,
            dataset=ds,
            logs=sum(logs.values()),
            spans=len(active),
            equal_seconds=sum(logs[x] == counts[x] for x in timeline),
            same_second=pairs[0],
            best_shift=best,
            best_count=pairs[best],
            fifo=fifo,
            start_ties=sum(n for n in start_count.values() if n > 1),
            end_ties=sum(n for n in end_count.values() if n > 1),
            fifo_seconds=sum(
                i == j
                for i, j in enumerate(
                    sorted(range(len(active)), key=lambda i: ends[i] // 1000000)
                )
            ),
            within_second=sum(a // 1000000 == (a + b) // 1000000 for a, b in active),
        )
        return row, p


def run():
    data = inventory()
    f = files()
    tr = {**paths("traces"), **trainpaths()}
    a = []
    b = []
    with ProcessPoolExecutor(2) as pool:
        for i, (r, p) in enumerate(
            pool.map(
                measure,
                [(c, f[c[0]], tr[c[0]]) for c in data if c[0] in tr and c[0] in f],
            ),
            1,
        ):
            a.append(r)
            if p:
                b.append(p)
            if not i % 20:
                print(i, file=sys.stderr, flush=True)
    write(DIR / "id_match.csv", a)
    write(DIR / "clock.csv", b)


def report():
    data = read(DIR / "id_match.csv")
    assert len(data) == 239
    for ds, part in grouped(data, "dataset").items():
        print(
            ds,
            len(part),
            {
                k: sum(int(r[k]) for r in part)
                for k in ["tokens", "distinct_tokens", "matches", "distinct_matches"]
            },
        )
    clocks = read(DIR / "clock.csv")
    starts = {r["case"]: r for r in read(DIR / "frontend.csv")}
    assert len(clocks) == 120 and all(
        starts[r["case"]]["started"] == r["logs"] for r in clocks
    )
    for ds, part in [("all", clocks), *grouped(clocks, "dataset").items()]:
        print(
            ds,
            len(part),
            {
                k: sum(int(r[k]) for r in part)
                for k in [
                    "logs",
                    "spans",
                    "same_second",
                    "equal_seconds",
                    "best_count",
                    "fifo",
                    "start_ties",
                    "end_ties",
                    "within_second",
                ]
            },
        )
        print(
            "best offset counts",
            Counter(r["best_shift"] for r in part),
            "abs case difference",
            sum(abs(int(r["logs"]) - int(r["spans"])) for r in part),
        )


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    report()
