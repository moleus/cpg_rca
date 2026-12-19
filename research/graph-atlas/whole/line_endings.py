"""Audit the two affected legacy parse caches. No Apache program runs."""

import csv
import pickle
import re
import sqlite3
import subprocess
import zlib
from pathlib import Path

from atlas.typed import base, link, repo, sg, tree


def main():
    assert repo in ("maven-surefire", "roller")
    with Path("results/eleventh-pairs.csv").open() as stream:
        cases = [r for r in csv.DictReader(stream) if r["repo"] == repo]
    git = ["git", "-C", link]
    reader = sg.Blobs(repo)
    cache = sqlite3.connect(
        (base / "cache" / (repo + ".db")).as_uri() + "?mode=ro", uri=True
    )
    bad = set()
    collisions = 0
    try:
        # Use a separate, unmodified reader for the original bytes.
        from atlas.typed import _blob_get

        for oid, packed in cache.execute("SELECT h,b FROM files"):
            data = _blob_get(reader, oid)
            if not re.search(rb"\r(?!\n)", data):
                continue
            bad.add(oid)
            original = sg.parsefile(data)[1]
            collisions += int(len(original) != len({m[0] for m in original}))
            corrected = reader.get(oid)
            assert len(corrected) == len(data)
            assert corrected.replace(b"\r\n", b"\n") == data.replace(
                b"\r\n", b"\n"
            ).replace(b"\r", b"\n")
            methods = sg.parsefile(corrected)[1]
            assert methods == pickle.loads(zlib.decompress(packed))[1]
            assert len(methods) == len({m[0] for m in methods})
    finally:
        reader.close()
        cache.close()
    scanned = total = 0
    for r in cases:
        paths = {p for p, h in tree(r["parent"]).items() if h in bad}
        if not paths:
            continue
        changed = (
            subprocess.check_output(
                [
                    *git,
                    "diff",
                    "--no-renames",
                    "--name-only",
                    "-z",
                    r["parent"],
                    r["fix"],
                ]
            )
            .decode()
            .split("\0")
        )
        assert paths.isdisjoint(changed), r["issue"]
        total += len(paths)
        scanned += 1
    print(
        repo,
        "blobs",
        len(bad),
        "old collisions",
        collisions,
        "occurrences",
        total,
        "parents",
        scanned,
        "changed paths",
        0,
    )


if __name__ == "__main__":
    main()
