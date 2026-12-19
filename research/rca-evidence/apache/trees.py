"""Only production Java files in the exact parent. Local cache contains paths & blob ids."""

import csv
import subprocess
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from build import prod


def cohort():
    keys = {
        r["issue"] for r in csv.DictReader(open("issues.csv")) if int(r["log_lines"])
    }
    return [
        r
        for r in csv.DictReader(open("links.csv"))
        if r["strict"] == "1" and r["issue"] in keys
    ]


def tree(args):
    root, repo, sha = args
    file = root / "trees" / sha
    if not file.exists():
        output = subprocess.check_output(
            [
                "git",
                "-C",
                str(root / repo),
                "-c",
                "core.quotepath=false",
                "ls-tree",
                "-r",
                sha,
            ]
        )
        cache = []
        for line in output.splitlines():
            if not line.endswith(b".java"):
                continue
            fields, path = line.split(b"\t", 1)
            if prod(path.decode()) and fields.split()[1] == b"blob":
                cache.append(fields.split()[2] + b"\t" + path)
        tmp = file.with_suffix(".partial")
        tmp.write_bytes(zlib.compress(b"\n".join(cache), 1))
        tmp.replace(file)
    return file.stat().st_size


def read_tree(root, sha):
    return {
        path: blob
        for blob, path in (
            line.split("\t", 1)
            for line in zlib.decompress((root / "trees" / sha).read_bytes())
            .decode()
            .splitlines()
        )
    }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    (root / "trees").mkdir(exist_ok=True)
    jobs = sorted({(root, row["repo"], row["parent"]) for row in cohort()})
    with ProcessPoolExecutor(3) as pool:
        for i, _ in enumerate(pool.map(tree, jobs)):
            if i % 100 == 0:
                print(i, len(jobs), flush=True)
