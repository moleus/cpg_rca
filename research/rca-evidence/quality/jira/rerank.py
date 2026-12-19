"""Re-run the unchanged lexical scorer locally, never sending text to a service."""

import csv
import gzip
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from inventory import DEEP, FRESH, HERE, exposure, query_file, read, scan, write


def lexical(work, root):
    from trees import read_tree

    exe = work / "lex"
    subprocess.run(
        ["g++", "-std=c++17", "-O3", str(DEEP / "lex.cpp"), "-o", str(exe)], check=True
    )
    for folder, cache, split in [
        (DEEP, "validation", "test"),
        (FRESH, "fresh", "fresh"),
    ]:
        group = [r for r in read(folder / "sample.csv") if r["split"] == split]
        for repo in sorted({r["repo"] for r in group}):
            with tempfile.TemporaryDirectory(dir=work) as directory:
                temp = Path(directory)
                ids = set()
                with (temp / "snapshots.tsv").open("w") as stream:
                    for case in group:
                        if case["repo"] != repo:
                            continue
                        files = read_tree(root / cache, case["parent"])
                        ids.update(files.values())
                        print("@" + case["key"], file=stream)
                        for sha in files.values():
                            print(sha, file=stream)
                print(repo, len(ids), flush=True)
                # Linux. Feed the original indexer through a pipe instead of
                # writing a second copy of the complete source snapshot.
                (temp / "sources.raw").symlink_to("/dev/stdin")
                with tempfile.TemporaryFile(dir=temp) as batch:
                    batch.write(("\n".join(sorted(ids)) + "\n").encode())
                    batch.seek(0)
                    with subprocess.Popen(
                        ["git", "-C", str(root / cache / repo), "cat-file", "--batch"],
                        stdin=batch,
                        stdout=subprocess.PIPE,
                    ) as git:
                        subprocess.run(
                            [
                                str(exe),
                                str(temp),
                                str(work / "queries.tsv"),
                                str(work / (repo + ".tsv")),
                            ],
                            stdin=git.stdout,
                            check=True,
                        )
                        assert git.wait() == 0
            yield work / (repo + ".tsv")


def top30(files):
    rows = []
    for file in files:
        with file.open() as stream:
            for row in csv.DictReader(stream, delimiter="\t"):
                rows.append(
                    {
                        k: row[k]
                        for k in (
                            "issue",
                            "selected",
                            "plus_throw",
                            "plus_frame",
                            "diagnostic",
                        )
                    }
                )
    return sorted(rows, key=lambda x: x["issue"])


def score(files):
    answers = {}
    observed = {}
    for folder in (DEEP, FRESH):
        with gzip.open(folder / "answers.jsonl.gz", "rt") as stream:
            for x in map(json.loads, stream):
                answers[x["issue"]] = {f for f, path in x["files"]}
        for row in read(folder / "observations.csv"):
            if row["split"] != "dev":
                observed[row["issue"]] = row
    result = []
    for file in files:
        with file.open() as stream:
            for row in csv.DictReader(stream, delimiter="\t"):
                k = row.pop("issue")

                def best(cell, k=k):
                    values = (s.split(":") for s in cell.split(",") if s)
                    return min(
                        (int(rank) for f, rank in values if int(f) in answers[k]),
                        default=0,
                    )

                data = {tag: best(cell) for tag, cell in row.items()}
                ref = observed[k]
                assert (data["selected"], data["first"]) == (
                    int(ref["full"]),
                    int(ref["first"]),
                ), k
                result.append(
                    dict(issue=k, repo=ref["repo"], split=ref["split"], **data)
                )
    assert {r["issue"] for r in result} == observed.keys() and len(result) == 2060
    return sorted(result, key=lambda r: r["issue"])


def run(root):
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        rows, queries, hints = scan(root)
        query_file(work / "queries.tsv", queries)
        del queries
        files = list(lexical(work, root))
        ranked = score(files)
        write(HERE / "inventory.csv.gz", rows)
        write(HERE / "ranks.csv", ranked)
        write(HERE / "top30.csv.gz", top30(files))
        write(HERE / "frame_names.csv", exposure(hints))


if __name__ == "__main__":
    run(Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp"))
