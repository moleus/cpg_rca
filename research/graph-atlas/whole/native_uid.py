"""Reconcile the two pre-fix C++ functions and the independent Java hunk."""

import csv
import gzip
import lzma
import os
from pathlib import Path
import re
import subprocess as sp
import sys
import tempfile

from whole.native_graph import syntax
from whole.native_sources import cases, inventory, read_blob, fetch_git, cache

ISSUE = "TRAFODION-5"
CPP = "core/sql/sqlshare/CatSQLShare.cpp"
JAVA = "core/sql/executor/HTableClient.java"
PAIR = Path("results/nineteenth-pairs.csv")
PRIOR = Path("whole/results/nineteenth")


def verify(mirrors, scratch, temp):
    row, = cases(ISSUE)
    files = inventory(mirrors, row)
    with PAIR.open() as stream:
        pair, = (r for r in csv.DictReader(stream) if r["issue"] == ISSUE)
    assert row["parent"] == pair["parent"]
    mirror = (mirrors / "trafodion.git").resolve()
    store = scratch / "blobs"
    repo = temp / "trafodion.git"
    sp.run(["git", "init", "--bare", "-q", repo], check=True)
    env = dict(os.environ, GIT_ALTERNATE_OBJECT_DIRECTORIES=str(mirror / "objects"),
               GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1")

    def git(*args, data=None):
        return sp.check_output(["git", "-C", repo, *args], input=data, env=env)

    versions = {(path, rev): git("rev-parse", pair[rev] + ":" + path).decode().strip()
                for path in (JAVA, CPP) for rev in ("parent", "fix")}
    for key in versions.values():
        if not (store / key).exists():
            try:
                raw = git("cat-file", "blob", key)
            except sp.CalledProcessError:
                fetch_git("https://github.com/apache/trafodion.git", [key], store)
            else:
                cache(store, key, raw)
        assert git("hash-object", "-w", "--stdin", data=read_blob(store, key)).decode().strip() == key
    check = sp.check_output(["perl", "atlas/uid_layout.pl", temp], env=env)
    assert check == Path("results/uid-layout.csv").read_bytes()
    fid, key, lang = files[CPP.encode()]
    assert key == versions[CPP, "parent"]
    nodes, _ = syntax(scratch, key, lang)
    raw = read_blob(store, key)
    rows = []
    with gzip.open(PRIOR / "targets.tsv.gz", "rt") as targets:
        target, = [r["method"] for r in csv.DictReader(targets, delimiter="\t") if r["issue"] == ISSUE]
    with lzma.open(PRIOR / "methods.tsv.xz", "rt") as stream:
        java_id, = [parts[1] for line in stream if line.startswith(ISSUE + "\t")
                    and (parts := line.split("\t", 3))[2] == target]
    assert java_id.isdigit() and target.startswith(JAVA + ":")
    lo, hi = map(int, target.rsplit(":", 1)[1].split(" ")[0].split("-"))
    for path in (JAVA, CPP):
        diff = git("diff", "--no-ext-diff", "--no-renames", "-U0", pair["parent"], pair["fix"], "--", path)
        hunks = [(int(a), int(b or 1)) for a, b in re.findall(rb"^@@ -(\d+)(?:,(\d+))? ", diff, re.M)]
        assert hunks
        for start, n in hunks:
            if path == JAVA:
                first, last, node, edits = lo, hi, "java:" + java_id, []
            else:
                found = [(j, rec) for j, rec in enumerate(nodes)
                         if rec[0] == "function" and rec[4] <= start <= rec[5]]
                # A file-level hunk outside any function keeps the unit as its owner.
                if not found:
                    found = [(j, rec) for j, rec in enumerate(nodes) if rec[0] == "unit"]
                (j, rec), = found
                first, last, node = rec[4], rec[5], f"{fid}.{j}"
                edits = [f"{fid}.{i}" for i, t in enumerate(nodes)
                         if t[0] in ("write", "update") and start <= t[4] < start+n]
            assert first <= start and start + n - 1 <= last
            rows.append(dict(issue=ISSUE, language="java" if path == JAVA else "cpp",
                             blob=versions[path, "parent"], first=start, lines=n,
                             kind="method" if path == JAVA else rec[0], node=node, lo=first, hi=last, writes=" ".join(edits)))
    anchors = [i for i, line in enumerate(raw.splitlines(), 1) if b"highOrderBits = (monNodeId << 8);" in line]
    assert len(anchors) == 2
    hits = [r for r in rows if r["language"] == "cpp" and
            any(r["first"] <= i < r["first"]+r["lines"] for i in anchors)]
    assert len({r["node"] for r in hits if r["writes"]}) == 2
    return rows


if __name__ == "__main__":
    assert __debug__
    with tempfile.TemporaryDirectory(dir=sys.argv[2]) as d:
        result = verify(Path(sys.argv[1]), Path(sys.argv[2]), Path(d))
    writer = csv.DictWriter(sys.stdout, fieldnames=result[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(result)
