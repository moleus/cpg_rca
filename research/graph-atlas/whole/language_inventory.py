"""Reconcile the file graph and acquire the additional syntax layer in scratch."""
from collections import Counter
import csv
import os
from pathlib import Path
import re
import subprocess as sp
import sys

from whole.native_sources import acquire, cases, language, read_blob, sha

TEST = re.compile(rb"(^|[./_\-])(tests?|testing|testdata|testcases?|fixtures?|specs?|__tests__|tck\d*)([./_\-]|$)|(?:Test|Tests|Spec)\.[^.]+$")
TARGET = {"native", "scripts", "jvm"}


def extension(path):
    name = path.rsplit(b"/", 1)[-1].lower()
    if b"." not in name:
        return "(none)"
    return "." + name.rsplit(b".", 1)[1].decode("utf-8", "backslashreplace")


def entries(mirrors, row):
    raw = sp.check_output(["perl", "atlas/file_graph.pl", mirrors, row["issue"]])
    assert sha(raw) == row["file_graph"]
    counts = Counter()
    seen = set()
    for line in raw.splitlines():
        bits = line.split(b"\t")
        if bits[0] != b"node":
            continue
        category = bits[2].decode()
        if category not in TARGET | {"other", "java"}:
            continue
        counts[category] += 1
        fid, key, path = int(bits[1]), bits[3].decode(), bytes.fromhex(bits[4].decode())
        assert fid not in seen
        seen.add(fid)
        yield fid, key, path, category
    for category in TARGET | {"other", "java"}:
        assert counts[category] == int(row[category])


def selected(mirrors, row):
    out = {}
    for fid, key, path, category in entries(mirrors, row):
        if category in TARGET and (category != "native" or language(path) == "unsupported"):
            assert path not in out
            out[path] = fid, key, category
    return out


def gather(mirrors, scratch, old):
    root = scratch / "blobs"
    root.mkdir(exist_ok=True)
    links = {(r["issue"], os.fsencode(r["path"])): r for r in
             csv.DictReader(open("results/nineteenth-linked.csv")) if r["mode"] == "160000"}
    for row in cases("all"):
        files = selected(mirrors, row)
        for _, key, _ in files.values():
            if (old / "blobs" / key).exists() and not (root / key).exists():
                read_blob(old / "blobs", key)
                os.link(old / "blobs" / key, root / key)
        for (issue, prefix), sub in links.items():
            if issue != row["issue"]:
                continue
            nested = {p[len(prefix)+1:]: files.pop(p) for p in list(files) if p.startswith(prefix + b"/")}
            if nested:
                acquire(dict(row, repo=sub["target"], parent=sub["object"]), nested, scratch)
        acquire(row, files, scratch)


if __name__ == "__main__":
    assert __debug__
    gather(*map(Path, sys.argv[1:]))
