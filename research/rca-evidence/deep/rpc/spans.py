"""Reconstruct local parent links, removing ambiguous IDs. Keep only numeric local caches."""

import os, hashlib, sys
from concurrent.futures import ProcessPoolExecutor
from source import ROOT, CODE, paths, cases, save, duckdb

SQL = (CODE / "calls.sql").read_text()
CACHE = ROOT / ("client-" + hashlib.sha256(SQL.encode()).hexdigest()[:10])
CACHE.mkdir(exist_ok=True)


def extract(job):
    row, file = job
    key = row[0]
    target = CACHE / (key + ".parquet")
    meta = target.with_suffix(".json")
    import json

    if target.exists() and meta.exists():
        return json.loads(meta.read_text())
    with duckdb.connect(config={"threads": 1, "memory_limit": "1GB"}) as con:
        steps = SQL.split("-- statement")
        for q in steps[:-1]:
            args = {}
            if "$input" in q:
                args["input"] = str(file)
            if "$inj" in q:
                args["inj"] = row[5]
            con.execute(q, args)
        con.execute("CREATE TEMP TABLE calls AS " + steps[-1], {"inj": row[5]})
        assert (
            con.execute(
                "select count(*) from calls where covered>server_us or covered<0 or inclusive_us<0"
            ).fetchone()[0]
            == 0
        )
        tmp = target.with_suffix(".partial")
        con.execute("COPY calls TO ? (FORMAT PARQUET, COMPRESSION ZSTD)", [str(tmp)])
        tmp.rename(target)
        vals = con.execute(
            """SELECT count(*), count(*) FILTER(failed),count(server_us), count(*) FILTER(nested>0), count(*) FILTER(failed and child_error), count(*) FILTER(covered>0),count(*) FILTER(covered>inclusive_us),count(distinct src),count(distinct dst) FROM calls"""
        ).fetchone()
        duplicates = con.execute(
            """SELECT count(*) FROM compact WHERE src<>dst AND multiplicity>1 AND ts>=? AND ts<?""",
            [(row[5] - 620) * 1000000, (row[5] + 300) * 1000000],
        ).fetchone()[0]
        record = dict(
            case=key,
            dataset=row[1],
            ambiguous=duplicates,
            **dict(
                zip(
                    "clients errors linked with_child cascades subtract clipped senders receivers".split(),
                    vals,
                )
            ),
        )
        assert record["clients"] > 0
        meta.write_text(json.dumps(record))
        return record


def run():
    files = paths("traces")
    jobs = [(c, files[c[0]]) for c in cases()]
    if "--sample" in sys.argv:
        print(extract(jobs[0]))
        print(extract(jobs[-1]))
        return
    rows = []
    with ProcessPoolExecutor(int(os.environ.get("WORKERS", "2"))) as pool:
        for i, r in enumerate(pool.map(extract, jobs), 1):
            rows.append(r)
            if not i % 10:
                print(i, r, flush=True)
    save("coverage.csv", rows)


if __name__ == "__main__":
    run()
