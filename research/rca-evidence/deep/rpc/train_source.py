"""One more independent microservice system. Same immutable revision of RCAEval."""

from source import SHA, CODE, get, duckdb, save, COLUMNS
from concurrent.futures import ThreadPoolExecutor
import csv


def cases():
    file, _ = get(
        "cases.parquet",
        "ec0008c90d0c97076bc98370ac824c3c5a49be95d00bd6d6044ea8061861d271",
    )
    return duckdb.execute(
        "select "
        + COLUMNS
        + " from read_parquet(?) where dataset in ('RE2-TT','RE3-TT') order by 1",
        [str(file)],
    ).fetchall()


def paths():
    with open(CODE / "train.csv") as f:
        return {
            r["path"].split("/")[0]: get(r["path"], r["sha256"], r["bytes"])[0]
            for r in csv.DictReader(f)
        }


def fetch(row):
    path, entry = get(row[0] + "/traces.parquet")
    with duckdb.connect(config={"threads": 1}) as con:
        assert (
            con.execute("select count(*) from read_parquet(?)", [str(path)]).fetchone()[
                0
            ]
            == row[7]
        )
    return entry


def download():
    entries = []
    with ThreadPoolExecutor(3) as pool:
        for i, m in enumerate(pool.map(fetch, cases()), 1):
            entries.append(m)
            if not i % 10:
                print(i, sum(e["bytes"] for e in entries), flush=True)
    save("train.csv", entries)


if __name__ == "__main__":
    if (CODE / "train.csv").exists():
        print("verified", len(paths()), SHA)
    else:
        download()
