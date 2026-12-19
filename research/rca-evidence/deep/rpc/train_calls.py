"""Form a local Train Ticket cache with linked child calls. No labels passed to extraction."""

import os, hashlib, json
from concurrent.futures import ProcessPoolExecutor
from source import ROOT, CODE, save, duckdb
from train_source import cases, paths

SQL = (CODE / "train.sql").read_text()
CACHE = ROOT / ("train-" + hashlib.sha256(SQL.encode()).hexdigest()[:10])
CACHE.mkdir(exist_ok=True)


def extract(job):
    key, ts, file = job
    target = CACHE / (key + ".parquet")
    meta = target.with_suffix(".json")
    if target.exists() and meta.exists():
        return json.loads(meta.read_text())
    with duckdb.connect(config={"threads": 1, "memory_limit": "1400MB"}) as con:
        steps = SQL.split("-- statement")
        for q in steps[:-1]:
            args = {}
            if "$input" in q:
                args["input"] = str(file)
            if "$inj" in q:
                args["inj"] = ts
            con.execute(q, args)
        con.execute("CREATE TEMP TABLE calls AS " + steps[-1], {"inj": ts})
        assert (
            con.execute(
                "select count(*) from calls where covered>inclusive_us or covered<0 or inclusive_us<0"
            ).fetchone()[0]
            == 0
        )
        tmp = target.with_suffix(".partial")
        con.execute("COPY calls TO ? (FORMAT PARQUET, COMPRESSION ZSTD)", [str(tmp)])
        tmp.rename(target)
        vals = con.execute(
            """SELECT count(*), count(*) FILTER(has_status),count(client_us),count(*) FILTER(nested>0),count(*) FILTER(covered>0),count(distinct service),count(distinct rpc) FROM calls"""
        ).fetchone()
        duplicates = con.execute(
            """SELECT count(*) FROM compact WHERE handler AND multiplicity>1 AND ts>=? AND ts<?""",
            [(ts - 620) * 1000000, (ts + 300) * 1000000],
        ).fetchone()[0]
        record = dict(
            case=key,
            ambiguous=duplicates,
            **dict(
                zip(
                    "handlers statuses linked with_child subtract services operations".split(),
                    vals,
                )
            ),
        )
        meta.write_text(json.dumps(record))
        return record


def run():
    files = paths()
    jobs = [(c[0], c[5], files[c[0]]) for c in cases()]
    rows = []
    with ProcessPoolExecutor(int(os.environ.get("WORKERS", "2"))) as pool:
        for i, r in enumerate(pool.map(extract, jobs), 1):
            rows.append(r)
            if not i % 10:
                print(i, r, flush=True)
    save("train_coverage.csv", rows)


if __name__ == "__main__":
    run()
