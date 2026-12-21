"""Find the exact parents needing the local javac recovery before graph runs."""

import csv
import hashlib
import os
import struct
import subprocess
import sys
from pathlib import Path

from .ninth import cache, dest, wave
from .ninth_graph import filehash
from .report import by_key


def parser_fix(directory):
    source = directory / "javac-source"
    compiled = directory / "javac-compiled"
    target = directory / "parser-fix"
    source.mkdir(exist_ok=True)
    name = source / "VirtualParser.java"
    url = "https://raw.githubusercontent.com/openjdk/jdk21u/jdk-21.0.13%2B9/src/jdk.compiler/share/classes/com/sun/tools/javac/parser/VirtualParser.java"
    data = subprocess.check_output(["curl", "-fsSL", "--retry", "3", url])
    assert (
        hashlib.sha256(data).hexdigest()
        == "25ae6990580e3cd9e9d30586a4fe6460e74000e070f35be6dadf238579ea9720"
    )
    text = data.decode()
    assert text.count("throw new AssertionError();") == 2
    text = text.replace(
        "        @Override\n        public int errPos()",
        "        private int virtualErrorPosition = -1;\n        @Override\n        public int errPos()",
    )
    text = text.replace(
        "throw new AssertionError();", "return virtualErrorPosition;", 1
    )
    text = text.replace("throw new AssertionError();", "virtualErrorPosition = pos;")
    name.write_text(text)
    subprocess.run(
        [
            "javac",
            "-proc:none",
            "--patch-module",
            "jdk.compiler=" + str(source),
            "-d",
            compiled,
            name,
        ],
        check=True,
    )
    rel = Path("com/sun/tools/javac/parser/VirtualParser$VirtualScanner.class")
    (target / rel).parent.mkdir(parents=True, exist_ok=True)
    data = (compiled / rel).read_bytes()
    (target / rel).write_bytes(data)
    assert list(target.rglob("*.class")) == [target / rel]
    print("virtual scanner", hashlib.sha256(data).hexdigest())


def parse(worker, name, body):
    for x in (name.encode(), body):
        worker.stdin.write(struct.pack(">I", len(x)))
        worker.stdin.write(x)
    worker.stdin.flush()
    reply = worker.stdout.readline()
    assert reply in (b"OK\n", b"JDK21\n"), (name, reply)
    return reply == b"OK\n"


def check(directory):
    classes = os.environ["WHOLE_CLASSES"]
    probe = directory / "probe"
    subprocess.run(
        [
            "javac",
            "-proc:none",
            "-cp",
            classes,
            "-d",
            probe,
            "whole/FourteenthParser.java",
        ],
        check=True,
    )

    def worker(extra):
        return subprocess.Popen(
            [
                "java",
                "-Xmx768m",
                "-Xss4m",
                "-XX:ActiveProcessorCount=1",
                *extra,
                "-cp",
                str(probe) + os.pathsep + classes,
                "FourteenthParser",
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        )

    plain = worker([])
    fixed = worker(["--patch-module", "jdk.compiler=" + str(directory / "parser-fix")])
    seen = {}
    reports = []
    bad = []
    for r in by_key("fourteenth-census").values():
        git = ["git", "-C", cache / (r["repo"] + ".git")]
        files = {}
        for item in subprocess.check_output(
            git + ["ls-tree", "-rz", "--full-tree", r["tree"]]
        ).split(b"\0"):
            if not item.endswith(b".java"):
                continue
            head, path = item.split(b"\t", 1)
            files[path.decode()] = head.decode().split()[2]
        assert (
            len(files) == int(r["regular_java"])
            and filehash(files) == r["java_manifest_sha256"]
        )
        fails = 0
        with subprocess.Popen(
            git + ["cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
        ) as p:
            for name, oid in sorted(files.items()):
                if (name, oid) not in seen:
                    p.stdin.write(oid.encode() + b"\n")
                    p.stdin.flush()
                    actual, kind, size = p.stdout.readline().split()
                    body = p.stdout.read(int(size))
                    assert (
                        actual.decode() == oid
                        and kind == b"blob"
                        and p.stdout.read(1) == b"\n"
                    )
                    assert (
                        hashlib.sha1(b"blob " + size + b"\0" + body).hexdigest() == oid
                    )
                    ok = parse(plain, name, body)
                    if not ok:
                        assert parse(fixed, name, body)
                    seen[name, oid] = ok
                if not seen[name, oid]:
                    bad.append([r["issue"], name, oid])
                    fails += 1
            p.stdin.close()
            assert p.wait() == 0
        reports.append([r["issue"], r["repo"], len(files), fails])
        if len(reports) % 10 == 0 or fails:
            print(len(reports), r["issue"], len(seen), fails, flush=True)
    for p in (plain, fixed):
        p.stdin.write(b"\0" * 4)
        p.stdin.close()
        assert p.wait() == 0
    assert len(reports) == 466 and sum(r[2] for r in reports) == 575415
    for name, header, rows in [
        ("parser", ["issue", "repo", "files", "assertions"], reports),
        ("parser-recovery", ["issue", "path", "blob"], bad),
    ]:
        with (dest / (name + ".csv")).open("w") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(header)
            w.writerows(rows)
    print(
        "checked pairs",
        len(seen),
        "assertions",
        len(bad),
        "distinct",
        sum(not v for v in seen.values()),
    )


if __name__ == "__main__":
    assert __debug__ and wave == "fourteenth" and not os.getenv("JAVA_TOOL_OPTIONS")
    (parser_fix if sys.argv[2] == "build" else check)(Path(os.environ["RUN"]))
