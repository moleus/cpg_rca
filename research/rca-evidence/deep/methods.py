"""Rebuild method text indices directly from cached pre-patch blobs."""

import sys, subprocess, csv, zlib
from pathlib import Path
from scope import TMP, ROOTS, cases, tree
from index_java import db, decode
from study import raw

CODE = Path(__file__).parent.resolve()
csv.field_size_limit(50000000)


def table(file):
    with open(file) as f:
        return {r["issue"]: r for r in csv.DictReader(f, delimiter="\t")}


def build(repo, queries, payload):
    print(repo, flush=True)
    records = cases(repo)
    with (TMP / "method_words.tsv").open("w") as stream:
        print(
            "issue",
            "named",
            "body",
            "masked",
            "severe",
            "literal",
            "residue",
            sep="\t",
            file=stream,
        )
        for c in records:
            k = c["key"]
            print(
                k,
                *[queries[k][x] for x in ("full", "body", "masked", "severe")],
                payload[k]["literal"],
                payload[k]["residue"],
                sep="\t",
                file=stream,
            )
    con = db(repo)
    output = TMP / ("methods-" + repo + ".tsv")
    staged = output.with_suffix(".partial")
    with (
        staged.open("wb") as out,
        subprocess.Popen(
            [str(TMP / "method_lex"), str(TMP / "method_words.tsv")],
            stdin=subprocess.PIPE,
            stdout=out,
        ) as job,
    ):
        send = job.stdin.write
        for sha, packed, definitions in con.execute(
            "select sha,source,defs from blobs"
        ):
            content = zlib.decompress(packed)
            defs = decode(definitions)
            send(f"{sha} {len(defs)} {len(content)}\n".encode())
            send(content)
            send(b"\n")
            for owner, name, arity, a, b, lo, hi in defs:
                send(f"{lo} {hi} {owner} {name}\n".encode())
        send(b"#\n")
        for c in records:
            k = c["key"]
            anchors = {r["anchor"][0] for r in raw(k)}
            files = tree(c)
            send(f"{k} {len(files)}\n".encode())
            send(
                "".join(
                    ("+" if i in anchors else "") + sha + "\n"
                    for i, sha in enumerate(files.values())
                ).encode()
            )
        job.stdin.close()
        if job.wait():
            raise RuntimeError("method search failed")
    con.close()
    staged.rename(output)


if __name__ == "__main__":
    subprocess.run(
        [
            "g++",
            "-std=c++17",
            "-O3",
            str(CODE / "method_lex.cpp"),
            "-o",
            str(TMP / "method_lex"),
        ],
        check=True,
    )
    q = table(TMP / "views.tsv")
    parts = table(TMP / "payload.tsv")
    for r in sys.argv[1:] or list(ROOTS):
        build(r, q, parts)
