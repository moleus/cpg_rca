"""Sequential Unicode field comparison of precisely the fields in each published log."""

import csv, gzip, sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import read, write, grouped, TMP, ROOT
from all_services import files, inventory
from source import duckdb

DIR = ROOT / "rpc"


def compare(job):
    item, file = job
    k, ds, _, _, _, _, expected, *_ = item
    raw = TMP / "fig" / (k + ".csv.gz")
    n = diff_t = diff_name = diff_body = nulls = both_blank = extra = 0
    if not file:
        assert not raw.exists() and not expected
    else:
        csv.field_size_limit(2**26)
        with (
            gzip.open(raw, "rt", encoding="utf-8", newline="") as src,
            duckdb.connect(config={"threads": 1}) as con,
        ):
            rows = csv.reader(src, strict=True)
            assert next(rows) == ["timestamp", "container_name", "message"]
            cursor = con.execute(
                "SELECT timestamp,container_name,message FROM read_parquet(?)",
                [str(file)],
            )
            while chunk := cursor.fetchmany(8192):
                for t, s, m in chunk:
                    r = next(rows, None)
                    if r is None:
                        extra += 1
                        continue
                    a, b, c = r
                    n += 1
                    diff_t += str(t) != a
                    diff_name += b != s
                    diff_body += c != m
                    nulls += int(t is None or s is None or m is None)
                    both_blank += int(not c and m is None)
            extra += sum(1 for _ in rows)
    return dict(
        case=k,
        dataset=ds,
        rows=n,
        index_rows=expected,
        unpaired=extra,
        time_diff=diff_t,
        service_diff=diff_name,
        message_diff=diff_body,
        parquet_nulls=nulls,
        empty_to_null=both_blank,
    )


def run():
    from figshare import SHA256

    assert (TMP / "fig" / "verified").read_text().strip() == SHA256
    paths = files()
    assert {p.name[:-7] for p in (TMP / "fig").glob("*.csv.gz")} == set(paths)
    out = []
    with ProcessPoolExecutor(2) as pool:
        for i, r in enumerate(
            pool.map(compare, [(c, paths.get(c[0])) for c in inventory()]), 1
        ):
            out.append(r)
            if not i % 20:
                print(i, r, file=sys.stderr, flush=True)
    write(DIR / "raw.csv", out)


def report():
    rows = read(DIR / "raw.csv")
    assert len(rows) == 360
    for ds, part in [("all", rows), *grouped(rows, "dataset").items()]:
        print(
            ds,
            len(part),
            sum(int(r["rows"]) > 0 for r in part),
            {k: sum(int(r[k]) for r in part) for k in list(rows[0])[2:]},
        )


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    report()
