"""One index per repository. Lookup always intersects with the parent tree."""

import sqlite3
import sys
import time
import zlib
from array import array
from collections import defaultdict

from index_java import db, decode
from inputs import TMP


def build(repo):
    start = time.monotonic()
    con = db(repo)
    result = sqlite3.connect(TMP / (repo + ".symbols"))
    result.execute("pragma synchronous=OFF")
    result.execute(
        "create table if not exists id(i integer primary key, sha text unique)"
    )
    result.execute(
        "create table if not exists lists(kind text, owner text, method text, arity int, hits blob, primary key(kind,owner,method,arity)) without rowid"
    )
    if result.execute("select count(*) from id").fetchone()[0]:
        raise ValueError("use a fresh cache")
    defs = defaultdict(lambda: array("I"))
    rev = defaultdict(lambda: array("I"))
    for i, (sha, rawdefs) in enumerate(
        con.execute("select sha,defs from blobs order by sha")
    ):
        result.execute("insert into id values (?,?)", (i, sha))
        for mid, (owner, method, n, *_) in enumerate(decode(rawdefs)):
            defs[owner, method, n].extend([i, mid])
    print(
        repo, "definitions", len(defs), round(time.monotonic() - start, 1), flush=True
    )
    for i, (sha, rawcalls) in enumerate(
        con.execute("select sha,calls from blobs order by sha")
    ):
        for mid, _, offset, owner, method, n in decode(rawcalls):
            if owner and (owner, method, n) in defs:
                rev[owner, method, n].extend([i, mid, offset])
    for kind, idx in [("D", defs), ("C", rev)]:
        result.executemany(
            "insert into lists values(?,?,?,?,?)",
            (
                (kind, *key, zlib.compress(vals.tobytes(), 1))
                for key, vals in sorted(idx.items())
            ),
        )
    result.execute("create index signature on lists(kind,method,arity)")
    result.commit()
    print(
        repo,
        "call signatures",
        len(rev),
        round(time.monotonic() - start, 1),
        flush=True,
    )


if __name__ == "__main__":
    for repo in sys.argv[1:]:
        build(repo)
