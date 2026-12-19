"""Measure boundary exposure on the actual log clock. Edges do not imply continuous coverage."""

from pathlib import Path
import sys
from concurrent.futures import ProcessPoolExecutor
from collections import defaultdict

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import ROOT, read, write, grouped
from statistics_paired import stats

DIR = ROOT / "rpc"


def one(job):
    from loss import rank, category
    from source import duckdb

    item, file = job
    k, ds, target, _, _, t, expected, *_ = item
    out = dict(case=k, dataset=ds, scenario=k.rsplit("_", 1)[0], service=target)
    left = right = occupied = longest = 0
    data = []
    if file:
        with duckdb.connect(config={"threads": 1}) as con:
            con.execute(
                """create temp table logs as select timestamp-CAST($t as bigint) as dt,
                container_name as s, coalesce(message,'') as m from read_parquet($file)""",
                dict(t=t, file=str(file)),
            )
            stamps = [
                a
                for (a,) in con.execute(
                    "select distinct dt from logs order by dt"
                ).fetchall()
            ]
            left, right = max(0, -stamps[0]), max(0, stamps[-1] + 1)
            w = [-301] + [a for a in stamps if -300 <= a < 300] + [300]
            occupied = len(w) - 2
            longest = max(b - a - 1 for a, b in zip(w, w[1:]))
            balanced = min(left, right, 300)
            data = con.execute(
                """select dt>=0 as post,dt>=-300 and dt<300 as reference_window,
            dt>=-600 and dt<600 as wide_window,dt>=-$n and dt<$n as balanced_window,
            s,m,count(*) from logs group by all""",
                dict(n=balanced),
            ).fetchall()
    out.update(
        rows=expected,
        left=left,
        right=right,
        occupied=occupied,
        max_empty=longest if file else 600,
    )
    assert sum(x[-1] for x in data) == expected
    windows = ["base", "wide", "balanced", "whole"]
    profile = {n: defaultdict(lambda: [0] * 6) for n in windows}
    for post, x, y, z, s, m, n in data:
        if not s:
            continue
        slot = 3 * post + category(m)
        for tag, keep in zip(windows, [x, y, z, True]):
            if keep:
                profile[tag][s][slot] += n
    for name, p in profile.items():
        out[name] = rank(p, target)
        out[name + "_target"] = sum(p.get(target, []))
    return out


def run():
    from all_services import files, inventory

    paths = files()
    with ProcessPoolExecutor(2) as pool:
        out = list(pool.map(one, [(item, paths.get(item[0])) for item in inventory()]))
    write(DIR / "windows.csv", out)


def report():
    data = read(DIR / "windows.csv")
    prior = {r["case"]: r for r in read(DIR / "loss.csv")}
    for r in data:
        assert r["base"] == prior[r["case"]]["actual"]
    for ds, part in [("all", data), *grouped(data, "dataset").items()]:
        print(
            ds,
            len(part),
            "file, spans full +/-300, every second populated, max empty >=30s among available",
            sum(int(r["rows"]) > 0 for r in part),
            sum(min(int(r["left"]), int(r["right"])) >= 300 for r in part),
            sum(int(r["occupied"]) == 600 for r in part),
            sum(int(r["rows"]) > 0 and int(r["max_empty"]) >= 30 for r in part),
        )
        for mode in ("base", "balanced", "wide", "whole"):
            v = stats(part, "base", mode, ci=False)
            print(
                mode,
                "target present",
                sum(int(r[mode + "_target"]) > 0 for r in part),
                "hits gain loss p",
                v["hits_b"],
                v["gain"],
                v["loss"],
                v["p"],
            )
    print(
        "Absent at 300, but present in file",
        [
            (r["case"], int(r["whole_target"]))
            for r in data
            if r["base_target"] == "0" and r["whole_target"] != "0"
        ],
    )


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    report()
