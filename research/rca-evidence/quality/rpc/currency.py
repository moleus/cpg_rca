"""Exploratory sentinel after inspecting missing services. Counts only, no exported identifiers."""

from pathlib import Path
import sys
from concurrent.futures import ProcessPoolExecutor
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import ROOT, read, write, grouped

DIR = ROOT / "rpc"


def one(job):
    from source import duckdb

    item, file, tr = job
    k, ds, _, _, _, t, *_ = item
    with duckdb.connect(config={"threads": 1}) as con:
        result = dict(case=k, dataset=ds, scenario=k.rsplit("_", 1)[0])
        for side, a, b in [("pre", t - 300, t), ("post", t, t + 300)]:
            spans = con.execute(
                """SELECT count(*) filter(operationName='grpc.hipstershop.CurrencyService/Convert'),
                    count(*) filter(operationName='grpc.hipstershop.CurrencyService/GetSupportedCurrencies'),count(*)
                FROM read_parquet(?) WHERE startTime>=? AND startTime<? AND lower(serviceName)='currencyservice'""",
                [str(tr), a * 1000000, b * 1000000],
            ).fetchone()
            messages = con.execute(
                """SELECT count(*) filter(message='conversion request successful'),
                count(*) filter(starts_with(message,'conversion request failed:')),
                count(*) filter(message='Getting supported currencies...'),count(*)
                FROM read_parquet(?) WHERE timestamp>=? AND timestamp<? AND container_name='currencyservice'""",
                [str(file), a, b],
            ).fetchone()
            for field, value in zip(
                [
                    "convert",
                    "supported",
                    "all_spans",
                    "success",
                    "failure",
                    "listed",
                    "all_logs",
                ],
                spans + messages,
            ):
                result[side + "_" + field] = value
        result["file_total"] = con.execute(
            "SELECT count(*) FROM read_parquet(?) WHERE container_name='currencyservice'",
            [str(file)],
        ).fetchone()[0]
        return result


def run():
    from all_services import files, inventory
    from source import paths

    f = files()
    tr = paths("traces")
    with ProcessPoolExecutor(2) as pool:
        out = list(
            pool.map(
                one,
                [(i, f[i[0]], tr[i[0]]) for i in inventory() if i[1].endswith("OB")],
            )
        )
    write(DIR / "currency.csv", out)


def count(r, key):
    return sum(int(r[s + "_" + key]) for s in ["pre", "post"])


def report():
    data = read(DIR / "currency.csv")
    cells = {
        r["case"]: r
        for r in read(DIR / "service.csv")
        if r["service"] == "currencyservice"
    }
    assert len(data) == len(cells) == 120
    for r in data:
        cell = cells[r["case"]]
        assert count(r, "all_logs") == int(cell["total"])
        assert count(r, "all_spans") == int(cell["spans_pre"]) + int(cell["spans_post"])
    for ds, part in grouped(data, "dataset").items():
        print(
            ds,
            len(part),
            "empty file for service",
            sum(int(r["file_total"]) == 0 for r in part),
        )
        for tag, group in [
            ("all", part),
            ("with_logs", [r for r in part if count(r, "all_logs")]),
        ]:
            for op, keys in [
                ("convert", ["success", "failure"]),
                ("supported", ["listed"]),
            ]:
                pairs = [
                    (count(r, op), sum(count(r, key) for key in keys)) for r in group
                ]
                assert all(x > 0 for x, y in pairs)
                print(
                    tag,
                    op,
                    "calls, events, median abs % gap, within 5%",
                    sum(x for x, y in pairs),
                    sum(y for x, y in pairs),
                    round(median([100 * abs(x - y) / x for x, y in pairs]), 4),
                    sum(20 * abs(x - y) <= x for x, y in pairs),
                    "/",
                    len(pairs),
                )
    print("case convert supported success failure listed all_logs file_total")
    for r in data:
        if r["scenario"] == "re2ob_currencyservice_delay":
            print(
                r["case"],
                *[
                    count(r, x)
                    for x in [
                        "convert",
                        "supported",
                        "success",
                        "failure",
                        "listed",
                        "all_logs",
                    ]
                ],
                r["file_total"],
            )


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    report()
