"""Immutable public RCAEval parquet. Never write messages or trace identifiers to the repo."""

import hashlib, sys, os, json, subprocess, csv
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import duckdb

CODE = Path(__file__).parent.resolve()
OB = CODE.parents[1] / "ob"
sys.path.insert(0, str(OB))
ROOT = Path(os.environ.get("RCA_EVAL", "/tmp/replay"))
ROOT.mkdir(parents=True, exist_ok=True)
SHA = "8b6c06a7a15bcecdbf70b611a13b789c5925dc17"
BASE = "https://huggingface.co/datasets/phamquiluan/RCAEval/resolve/" + SHA + "/"
COLUMNS = '"case",dataset,root_cause_service,fault,repetition,inject_time,n_logs,n_traces,time_start,time_end'


def get(path, expected=None, size=None):
    if path == "cases.parquet":
        existing = OB / (SHA + ".parquet")
    else:
        existing = (
            OB / (path.split("/")[0] + ".parquet")
            if path.endswith("logs.parquet")
            else None
        )
    target = ROOT / path
    if existing is not None and existing.exists():
        target = existing
    if not target.exists():
        target.parent.mkdir(exist_ok=True, parents=True)
        tmp = target.with_suffix(".partial")
        subprocess.run(
            [
                "curl",
                "-fsSL",
                "--retry",
                "4",
                "--max-time",
                "150",
                BASE + path,
                "-o",
                str(tmp),
            ],
            check=True,
        )
        tmp.rename(target)
    with target.open("rb") as f:
        h = hashlib.file_digest(f, "sha256").hexdigest()
    if expected:
        assert h == expected, path
    n = target.stat().st_size
    if size:
        assert n == int(size)
    return target, dict(path=path, sha256=h, bytes=n)


def cases():
    file, _ = get(
        "cases.parquet",
        "ec0008c90d0c97076bc98370ac824c3c5a49be95d00bd6d6044ea8061861d271",
    )
    return duckdb.execute(
        "select "
        + COLUMNS
        + " from read_parquet(?) where dataset in ('RE2-OB','RE3-OB') order by 1",
        [str(file)],
    ).fetchall()


def paths(kind):
    with open(CODE / (kind + ".csv")) as f:
        return {
            r["path"].split("/")[0]: get(r["path"], r["sha256"], r["bytes"])[0]
            for r in csv.DictReader(f)
        }


def save(file, rows):
    with open(CODE / file, "w") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def download(kind):
    if (CODE / (kind + ".csv")).exists():
        print("verified", kind, len(paths(kind)))
        return
    rows = cases()
    assert len(rows) == 120

    def fetch(row):
        key = row[0]
        path = key + "/" + kind + ".parquet"
        target, m = get(path)
        # Compare row count with the independent catalog.
        with duckdb.connect(config={"threads": 1}) as con:
            count = con.execute(
                "SELECT COUNT(*) FROM read_parquet(?)", [str(target)]
            ).fetchone()[0]
            assert count == row[6 if kind == "logs" else 7], (key, count)
        return m

    records = []
    with ThreadPoolExecutor(4) as pool:
        for i, m in enumerate(pool.map(fetch, rows), 1):
            records.append(m)
            if i % 10 == 0:
                print(i, kind, sum(r["bytes"] for r in records), flush=True)
    save(kind + ".csv", records)


if __name__ == "__main__":
    for x in sys.argv[1:]:
        download(x)
