"""Log availability, time collisions and measurements corroborated by trace events."""

import sys
from pathlib import Path
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import read, write, grouped, OLD, TMP, ROOT
from all_services import files, inventory
from source import duckdb, paths
from train_source import paths as trainpaths

DIR = ROOT / "rpc"


def query(con, sql, params=()):
    result = con.execute(sql, params)
    keys = [d[0] for d in result.description]
    return [dict(zip(keys, row)) for row in result.fetchall()]


def interval_counts(con, file, t):
    con.execute(
        """CREATE TEMP TABLE log AS
      SELECT coalesce(container_name,'') AS s, timestamp-CAST($t AS BIGINT) AS dt,
        coalesce(message,'') AS m FROM read_parquet($file)
        WHERE timestamp>=CAST($t AS BIGINT)-300 AND timestamp<CAST($t AS BIGINT)+300""",
        dict(t=t, file=str(file)),
    )
    by = query(
        con,
        r"""WITH bins AS (
      SELECT s,dt, count(*) AS n, sum((length(trim(m))=0)::int) AS blank,
        sum((length(m)>2000)::int) AS long_lines,
        sum((length(m) IN (1024,2048,4096,8192,16384))::int) AS edge,
        sum((strpos(m,chr(10))>0)::int) AS multi,
        sum((strpos(m,chr(65533))>0)::int) AS replacement_chars,
        sum((ends_with(rtrim(m),'...') OR ends_with(rtrim(m),'…'))::int) AS ellipsis,
        sum(regexp_matches(m,'(?i)(request[._ -]?id|trace[._ -]?id|span[._ -]?id|http[.]req[.]id)[^[:alnum:]]{1,8}[[:alnum:]-]{6,}')::int) AS has_id,
        sum((regexp_matches(m,'(?i)[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}'))::int) AS uuid,
        count(distinct m) AS uniq, max(length(m)) AS longest
      FROM log GROUP BY 1,2)
      SELECT s, sum(n) AS total,sum(n) FILTER(dt<0) AS pre,sum(n) FILTER(dt>=0) AS post,
      count(*) FILTER(dt<0) AS seconds_pre,count(*) FILTER(dt>=0) AS seconds_post,
      sum(blank) AS blank,sum(long_lines) AS long_lines,sum(edge) AS edge,sum(multi) AS multi,
      sum(replacement_chars) AS replacement_chars,sum(ellipsis) AS ellipsis,
      sum(has_id) AS has_id,sum(uuid) AS uuid,sum(n-uniq) AS repeat_rows,max(longest) AS longest,
      sum(n) FILTER(n>1) AS tied FROM bins GROUP BY 1 ORDER BY 1""",
    )
    return {r.pop("s"): {k: int(v or 0) for k, v in r.items() if k != "s"} for r in by}


def one(job):
    item, file, tr = job
    k, ds, target, _, _, t, *_ = item
    with duckdb.connect(config={"threads": 1}) as con:
        fields = interval_counts(con, file, t) if file else {}
        spans = {}
        if tr:
            spans = {
                name: (a, b)
                for name, a, b in con.execute(
                    """
            SELECT CASE WHEN lower(serviceName)='frontendservice' THEN 'frontend' ELSE lower(serviceName) END,
               count(*) FILTER(startTime<CAST($t AS BIGINT)*1000000),count(*) FILTER(startTime>=CAST($t AS BIGINT)*1000000)
            FROM read_parquet($tr)
            WHERE startTime>=(CAST($t AS BIGINT)-300)*1000000 AND startTime<(CAST($t AS BIGINT)+300)*1000000
              AND length(serviceName)>0 GROUP BY 1""",
                    dict(t=t, tr=str(tr)),
                ).fetchall()
            }
        rows = []
        for s in sorted(set(fields) | set(spans) | {target}):
            f = fields.get(s, {})
            a, b = spans.get(s, (0, 0))
            rows.append(
                dict(
                    case=k,
                    dataset=ds,
                    service=s,
                    target=int(s == target),
                    has_file=int(bool(file)),
                    with_trace=int(bool(tr)),
                    spans_pre=a,
                    spans_post=b,
                    **{
                        key: f.get(key, 0)
                        for key in "total pre post seconds_pre seconds_post blank long_lines edge multi replacement_chars ellipsis has_id uuid repeat_rows longest tied".split()
                    },
                )
            )
        match = []
        if ds.endswith("OB"):
            for name in ["GetQuote", "ShipOrder"]:
                incoming = con.execute(
                    """SELECT count(*) FROM read_parquet($tr)
                     WHERE startTime>=(CAST($t AS BIGINT)-300)*1000000 AND startTime<(CAST($t AS BIGINT)+300)*1000000
                     AND operationName=$operation AND lower(serviceName)<>'shippingservice'""",
                    dict(
                        t=t, tr=str(tr), operation="hipstershop.ShippingService/" + name
                    ),
                ).fetchone()[0]
                a, b = con.execute(
                    "SELECT count(*) FILTER(m=?),count(*) FILTER(m=?) FROM log WHERE s='shippingservice'",
                    [
                        "[" + name + "] received request",
                        "[" + name + "] completed request",
                    ],
                ).fetchone()
                match.append(
                    dict(
                        case=k,
                        dataset=ds,
                        operation=name,
                        client_calls=incoming,
                        started=a,
                        completed=b,
                    )
                )
            a, b, overlap, nonsingle, ids = con.execute("""WITH bins AS (
              SELECT dt, count(*) FILTER(m='request started') AS a,
                 count(*) FILTER(m='request complete') AS b,
                 count(*) FILTER(contains(m,'http.req.id')) AS ids FROM log WHERE s='frontend' GROUP BY dt)
              SELECT sum(a),sum(b),sum(a) FILTER(a>1),count(*) FILTER(a>1),sum(ids) FROM bins""").fetchone()
            match.append(
                dict(
                    case=k,
                    dataset=ds,
                    operation="frontend",
                    client_calls="",
                    started=a or 0,
                    completed=b or 0,
                    same_second_starts=overlap or 0,
                    busy_seconds=nonsingle or 0,
                    explicit_request_id=ids or 0,
                )
            )
    return rows, match


def run():
    data = inventory()
    f = files()
    tr = {**paths("traces"), **trainpaths()}
    rows = []
    pairs = []
    frontend = []
    with ProcessPoolExecutor(2) as pool:
        for i, (r, m) in enumerate(
            pool.map(one, [(c, f.get(c[0]), tr.get(c[0])) for c in data]), 1
        ):
            rows.extend(r)
            if m:
                pairs.extend(m[:2])
                frontend.append(m[2])
            if not i % 20:
                print(i, file=sys.stderr, flush=True)
    write(DIR / "service.csv", rows)
    write(DIR / "shipping.csv", pairs)
    write(DIR / "frontend.csv", frontend)


def report():
    data = read(DIR / "service.csv")
    cases = grouped(data, "case")
    for x in read(OLD / "all_cases.csv"):
        rr = cases[x["case"]]
        for col in ["pre", "post"]:
            assert sum(int(r[col]) for r in rr if r["service"]) == int(x[col])
        assert sum(int(r["total"]) > 0 and int(r["target"]) for r in rr) == int(
            x["target_present"]
        )
    for ds, part in [("all", data), *grouped(data, "dataset").items()]:
        print(
            ds,
            {
                k: sum(int(r[k]) for r in part)
                for k in "total blank long_lines edge replacement_chars ellipsis multi has_id uuid repeat_rows tied".split()
            },
            "max_len",
            max(int(r["longest"]) for r in part),
        )
        targets = [r for r in part if r["target"] == "1"]
        print(
            "target runs, any, pre, post, both, nonblank, trace_pre_and_post, active_trace_no_logs, active_trace_no_logs_given_file",
            len(targets),
            *[sum(int(r[f]) > 0 for r in targets) for f in ["total", "pre", "post"]],
            sum(min(int(r["pre"]), int(r["post"])) > 0 for r in targets),
            sum(int(r["total"]) > int(r["blank"]) for r in targets),
            sum(min(int(r["spans_pre"]), int(r["spans_post"])) > 0 for r in targets),
            *[
                sum(
                    int(r["spans_pre"]) + int(r["spans_post"]) > 0
                    and int(r["total"]) == 0
                    and int(r["has_file"]) >= n
                    for r in targets
                )
                for n in [0, 1]
            ],
        )
        active = [
            r
            for r in part
            if int(r["spans_pre"]) + int(r["spans_post"]) >= 20 and int(r["has_file"])
        ]
        print(
            "service/case >=20 spans with log file, no log, services",
            len(active),
            sum(not int(r["total"]) for r in active),
            Counter(r["service"] for r in active if not int(r["total"])).most_common(8),
        )
    for ds, part in grouped(read(DIR / "frontend.csv"), "dataset").items():
        print(
            ds,
            "frontend",
            {
                k: sum(int(r[k]) for r in part)
                for k in "started completed same_second_starts busy_seconds explicit_request_id".split()
            },
        )
    for ds, part in grouped(read(DIR / "shipping.csv"), "dataset").items():
        for op, rows in grouped(part, "operation").items():
            print(
                ds,
                op,
                {
                    k: sum(int(r[k]) for r in rows)
                    for k in "client_calls started completed".split()
                },
                "sum_abs_diff",
                sum(abs(int(r["started"]) - int(r["client_calls"])) for r in rows),
                "exact",
                sum(int(r["started"]) == int(r["client_calls"]) for r in rows),
                "of",
                len(rows),
            )


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    report()
