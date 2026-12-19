"""Portable I/O. Only aggregate or symbolic fields go in the published tables."""

import csv, json, gzip, os, zlib, sys
from pathlib import Path
from collections import defaultdict

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
DEEP = LAB / "deep"
JIRA = LAB / "quality/jira"
sys.path.insert(0, str(JIRA))
TEMP = Path(os.environ.get("HARD_CACHE", "/tmp/hard"))
TMP = Path(os.environ.get("HARD_DATA", "/tmp"))
TEMP.mkdir(exist_ok=True, parents=True)


def root(repo):
    return TMP / (
        "apache"
        if repo in ("hadoop", "hive", "flink", "zookeeper")
        else "validation"
        if repo in ("hbase", "cassandra", "kafka")
        else "fresh"
    )


def dbroot(repo):
    return TMP / "fresh/work" if root(repo).name == "fresh" else TMP / "deep"


def tree(r):
    s = (
        zlib.decompress((root(r["repo"]) / "trees" / r["parent"]).read_bytes())
        .decode()
        .splitlines()
    )
    return [tuple(x.split("\t", 1)) for x in s]


def read(path):
    p = HERE / path
    with gzip.open(p, "rt") if str(p).endswith(".gz") else p.open() as f:
        return list(csv.DictReader(f))


def write(path, rows):
    rows = iter(rows)
    first = next(rows)
    with (HERE / path).open("w") as f:
        w = csv.DictWriter(f, first.keys(), lineterminator="\n")
        w.writeheader()
        w.writerow(first)
        w.writerows(rows)


def indexed(rows, k="issue"):
    out = {}
    for x in rows:
        key = x[k]
        assert key not in out, key
        out[key] = x
    return out


def by(rows, k):
    d = defaultdict(list)
    for r in rows:
        d[r[k]].append(r)
    return dict(d)


def table(name):
    return read(DEEP / name) + read(DEEP / "fresh" / name)


def jsondata(name):
    for d in [DEEP, DEEP / "fresh"]:
        with gzip.open(d / (name + ".jsonl.gz")) as f:
            yield from map(json.loads, f)


def batches():
    return indexed(table("sample.csv"), "key")


def all_rows():
    return (
        read(LAB / "quality/catalog.csv")
        + read(LAB / "quality/excluded_frames.csv")
        + read(LAB / "quality/atlas_reserve.csv")
    )
