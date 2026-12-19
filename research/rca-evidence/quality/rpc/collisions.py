"""When several real events have the same timestamp, container and message.
Simulate collapsing them per second. No assumption that the exporter deduplicates."""

import sys
from pathlib import Path
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import ROOT, read, write, grouped
from statistics_paired import stats

DIR = ROOT / "rpc"


def one(job):
    from loss import rank, category
    from source import duckdb

    item, file = job
    k, ds, target, _, _, t, *_ = item
    out = dict(case=k, dataset=ds, scenario=k.rsplit("_", 1)[0])
    data = []
    if file:
        with duckdb.connect(config={"threads": 1}) as con:
            data = con.execute(
                """SELECT timestamp>=CAST($t as bigint),container_name,
            coalesce(message,'') as m,count(*),count(distinct timestamp)
            FROM read_parquet($file) WHERE timestamp>=CAST($t AS BIGINT)-300 AND timestamp<CAST($t AS BIGINT)+300
            GROUP BY ALL""",
                dict(t=t, file=str(file)),
            ).fetchall()
    base = defaultdict(lambda: [0] * 6)
    kept = defaultdict(lambda: [0] * 6)
    dropped = dropped_start = dropped_end = 0
    for post, s, m, n, sec in data:
        dropped += n - sec
        if s == "frontend" and ds.endswith("OB"):
            if m == "request started":
                dropped_start += n - sec
            if m == "request complete":
                dropped_end += n - sec
        if not s:
            continue
        slot = 3 * post + category(m)
        base[s][slot] += n
        kept[s][slot] += sec
    return dict(
        **out,
        dropped=dropped,
        dropped_start=dropped_start,
        dropped_end=dropped_end,
        actual=rank(base, target),
        collapsed=rank(kept, target),
    )


def run():
    from all_services import files, inventory

    paths = files()
    with ProcessPoolExecutor(2) as pool:
        out = list(pool.map(one, [(item, paths.get(item[0])) for item in inventory()]))
    write(DIR / "collisions.csv", out)


def report():
    data = read(DIR / "collisions.csv")
    prior = {r["case"]: r for r in read(DIR / "loss.csv")}
    counts = grouped(read(DIR / "service.csv"), "case")
    assert len(data) == 360
    for r in data:
        assert r["actual"] == prior[r["case"]]["actual"]
        assert int(r["dropped"]) == sum(
            int(x["repeat_rows"]) for x in counts[r["case"]]
        )
    for ds, part in [("all", data), *grouped(data, "dataset").items()]:
        v = stats(part, "actual", "collapsed", ci=False)
        print(
            ds,
            len(part),
            "collapsed start end",
            *[
                sum(int(r[k]) for r in part)
                for k in ["dropped", "dropped_start", "dropped_end"]
            ],
            "before after gain loss p",
            v["hits_a"],
            v["hits_b"],
            v["gain"],
            v["loss"],
            v["p"],
        )
    print("local same-second collisions among unique start events")
    for name, p in grouped(read(ROOT / "live/trials.csv"), "run").items():
        distinct = len({(r["trial"], r["start_second"]) for r in p})
        print(name, len(p), distinct, len(p) - distinct)


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    report()
