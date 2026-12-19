"""Rebind published candidate coordinates to parent source lines. No Jira text."""

from common_a import read, by, tree, batches, dbroot, AD
import csv, gzip, io, json, sqlite3, zlib
from functools import lru_cache


def extract():
    group = batches()

    @lru_cache(maxsize=10)
    def db(repo):
        return sqlite3.connect(
            "file:" + str(dbroot(repo) / (repo + ".sqlite")) + "?mode=ro", uri=True
        )

    @lru_cache(maxsize=4096)
    def defs(repo, sha):
        packed = (
            db(repo).execute("select defs from blobs where sha=?", (sha,)).fetchone()[0]
        )
        return {r[5]: r for r in json.loads(zlib.decompress(packed))}

    with (
        gzip.GzipFile(str(AD / "locations.csv.gz"), "wb", mtime=0) as f,
        io.TextIOWrapper(f) as text,
    ):
        w = csv.writer(text, lineterminator="\n")
        w.writerow(["issue", "file", "byte", "path", "owner", "method", "arity"])
        for k, rs in by(read("candidates.csv"), "issue").items():
            meta = group[k]
            paths = tree(meta)
            for r in rs:
                sha, path = paths[int(r["file"])]
                owner, name, arity, a, b, _, _ = defs(meta["repo"], sha)[int(r["byte"])]
                assert int(r["lo"]) == a and int(r["hi"]) == b
                w.writerow([k, r["file"], r["byte"], path, owner, name, arity])


if __name__ == "__main__":
    extract()
