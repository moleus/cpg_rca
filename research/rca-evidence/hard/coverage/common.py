"""Read-only local inputs. Cohort and snapshot order follow deep/inputs.py."""

import csv
import gzip
import json
import os
import sqlite3
import zlib
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = Path(os.environ.get("RCA_COVERAGE", "/tmp/graphquality"))
BASE = Path(os.environ.get("RCA_EVIDENCE", HERE.parents[1]))
DEEP = BASE / "deep"
FRESH = DEEP / "fresh"
LOGNAMES = {
    "trace",
    "debug",
    "info",
    "warn",
    "error",
    "fatal",
    "warning",
    "severe",
    "log",
    "println",
    "print",
}
SKIP = {"info", "warn", "trace", "error", "debug", "fatal", "println", "log"}
BLOCK = {
    "equals",
    "toString",
    "hashCode",
    "close",
    "size",
    "valueOf",
    "parse",
    "read",
    "write",
    "format",
    "length",
    "isEmpty",
}


def read(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def write(path, rows):
    rows = list(rows)
    with path.open("w") as stream:
        w = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def cohort():
    result = defaultdict(list)
    for folder in (DEEP, FRESH):
        for r in read(folder / "sample.csv"):
            result[r["repo"]].append(r)
    return dict(result)


def root(case):
    return (
        Path(os.environ.get("RCA_CACHES", "/tmp"))
        / {"dev": "apache", "test": "validation", "fresh": "fresh"}[case["split"]]
    )


def cache(case):
    return (
        root(case) / "work" if case["split"] == "fresh" else root(case).parent / "deep"
    )


def connect(case, suffix="sqlite"):
    path = cache(case) / (case["repo"] + "." + suffix)
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)


def tree(case):
    raw = zlib.decompress((root(case) / "trees" / case["parent"]).read_bytes())
    return [line[:40].decode("ascii") for line in raw.splitlines()]


def decode(b):
    return json.loads(zlib.decompress(b))


def records(folder, kind):
    with gzip.open(folder / (kind + ".jsonl.gz"), "rt") as stream:
        yield from map(json.loads, stream)


def was_body(src, decl):
    return src[decl[6] - 1 : decl[6]] == b"}"
