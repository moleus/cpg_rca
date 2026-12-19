"""Public inventory. All source material and unredacted issues stay outside Git."""

import csv
import hashlib
import json
import os
import sys
import zlib
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "apache"
sys.path.insert(0, str(BASE))
import build
from trees import read_tree,tree as cache_tree # noqa: F401

TMP = Path(os.environ.get("RCA_DEEP", "/tmp/deep"))
TMP.mkdir(exist_ok=True, parents=True)
ROOTS = {
    "hive": Path("/tmp/apache"),
    "hadoop": Path("/tmp/apache"),
    "hbase": Path("/tmp/validation"),
    "cassandra": Path("/tmp/validation"),
}


def root(r):
    return Path(os.environ.get("RCA_" + r.upper(), ROOTS[r]))


def read(path):
    with open(path) as f:
        return list(csv.DictReader(f))


def write(path, rows):
    rows = list(rows)
    with open(path, "w") as f:
        out = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def select():
    path = TMP / "overlap.csv"
    if not path.exists():
        import subprocess

        path.write_bytes(
            subprocess.check_output(
                [
                    "curl",
                    "-fsSL",
                    "--retry",
                    "3",
                    "https://raw.githubusercontent.com/moleus/cpg_rca/65e46880829154ed9044b107c185eb6f576d28a5/research/graph-atlas/results/overlap.csv",
                ]
            )
        )
    assert (
        hashlib.sha256(path.read_bytes()).hexdigest()
        == "5dce66ad05af273e779186b8bde87aa4cb3c1e7d9f9efba39d0bab93c84091a2"
    )
    excluded = {
        x["issue"]
        for x in read(path)
        if max(x[k] for k in ("atlas", "order", "parent", "fix")) == "1"
    }
    for x in read(BASE / "cases.csv"):
        r = x["repository"]
        if r not in ROOTS or int(x["log_lines"]) < 1:
            continue
        if r in ("cassandra", "hbase") and x["issue"] in excluded:
            continue
        assert x["paths_truncated"] == "0"
        yield dict(
            key=x["issue"],
            repo=r,
            parent=x["parent"],
            split="dev" if r in ("hadoop", "hive") else "test",
            prior=int(x["issue"] in excluded),
        )


def cases(repo=None):
    return [x for x in read(HERE / "sample.csv") if not repo or repo == x["repo"]]


def tree(case):
    data = (root(case["repo"]) / "trees" / case["parent"]).read_bytes()
    return {
        p: b
        for b, p in (
            s.split("\t", 1) for s in zlib.decompress(data).decode().splitlines()
        )
    }


def logs():
    data = {c["issue"]: c for c in read(BASE / "cases.csv")}
    wanted = {x["key"] for x in cases()}
    out = {}
    for d in set(root(r) for r in ROOTS):
        for file in sorted((d / "jira").glob("*/*.json")):
            for x in json.loads(file.read_bytes())["issues"]:
                k = x["key"]
                if k not in wanted:
                    continue
                f = x["fields"]
                assert build.digest(f) == data[k]["fields_sha256"]
                out[k] = list(build.lines(f["description"] or ""))
                assert len(out[k]) == int(data[k]["log_lines"])
                wanted.remove(k)
    assert not wanted
    return out


if __name__ == "__main__":
    rows = list(select())
    write(HERE / "sample.csv", rows)
    print(Counter((r["repo"], r["split"], r["prior"]) for r in rows))
    lines = logs()
    print(len(lines), sum(map(len, lines.values())))
    (TMP / "logs.json").write_text(json.dumps(lines))
