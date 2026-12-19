"""Replay the exact pre-fix and post-fix Nutch path transformation without HTTP."""

import csv
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path


def entry(file):
    with open("results/" + file + ".csv") as stream:
        (row,) = (r for r in csv.DictReader(stream) if r["issue"] == "NUTCH-2386")
    return row


def compile_source(lines, work):
    template = Path("runtime/PathProbe.java.in").read_text().splitlines()
    assert len(template) < 57
    code = template + [""] * (56 - len(template)) + lines[56:275] + ["}"]
    source = work / "BasicURLNormalizer.java"
    source.write_text("\n".join(code) + "\n")
    subprocess.run(
        ["javac", "-g:source,lines", "-proc:none", "-d", work, source],
        check=True, timeout=30
    )
    command = ["java", "-XX:ActiveProcessorCount=1", "-Xmx96m", "-cp", work,
               "BasicURLNormalizer"]
    result = subprocess.check_output(command, timeout=25, text=True)
    assert result == subprocess.check_output(command, timeout=25, text=True)
    rows = [line.split(",") for line in result.splitlines()]
    assert len(rows) == 134 and all(len(r) == 4 for r in rows)
    return rows


def main(root):
    row = entry("ninth-pairs")
    ancestor = entry("project-versions")["report_ancestor"]
    path = ("src/plugin/urlnormalizer-basic/src/java/org/apache/nutch/"
            "net/urlnormalizer/basic/BasicURLNormalizer.java")
    cmd = ["git", "--no-replace-objects", "-C", root / "ninth/nutch.git"]
    assert subprocess.check_output(
        cmd + ["rev-parse", row["fix"] + "^"], text=True
    ).strip() == row["parent"]

    def blob(rev):
        return subprocess.check_output(cmd + ["cat-file", "blob", rev + ":" + path])

    before, after = blob(row["parent"]), blob(row["fix"])
    assert before == blob(ancestor)
    assert hashlib.sha256(before).hexdigest() == "e07896a6498c049b8cfc89c3676286bd8d23cf669c58c5d2a74ff07e2aa8fa49"
    assert hashlib.sha256(after).hexdigest() == "93443210c7500a8f3e40705ffb67f63a9725181acea0ffeea44fbb9e2374190d"
    src = [b.decode().splitlines() for b in (before, after)]
    assert len(src[0]) == len(src[1])
    assert [i for i, (a, b) in enumerate(zip(*src), 1) if a != b] == [253]
    results = []
    for lines in src:
        with tempfile.TemporaryDirectory() as work:
            results.append(compile_source(lines, Path(work)))
    pairs = list(zip(*results, strict=True))
    assert [a[:2] for a, _ in pairs] == [
        [k, str(i)] for k, size in (("ascii", 128), ("path", 6)) for i in range(size)
    ]
    assert [i for i, (a, b) in enumerate(pairs) if a != b] == [123, 125, 128]
    for i, (a, b) in enumerate(pairs):
        assert a[:2] == b[:2]
        if i in (123, 125):
            assert a[2:] == [f"{i:02x}", "0"]
            assert b[2:] == [f"%{i:02X}".encode().hex(), "1"]
    assert pairs[128][0][2:] == ["/{{name}}", "0"]
    assert pairs[128][1][2:] == ["/%7B%7Bname%7D%7D", "1"]
    assert all(a[3] == b[3] == "1" for a, b in pairs[129:])
    print("kind,index,parent,parent_valid,fix,fix_valid")
    for a, b in pairs:
        print(",".join(a + b[2:]))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    main(Path(sys.argv[1]))
