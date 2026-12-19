"""Recompile only the reviewed Git spans and check JVM observations against the archive."""

import argparse
import csv
import hashlib
import io
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCES = "db48cda745437d80ce452987d82b232cba5cb72ba525d45087f92a98ffa27851"
EXPORT = "--add-exports=java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED"
TREE = "--add-exports=java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED"
JVM = [
    "-XX:-OmitStackTraceInFastThrow",
    "-XX:ActiveProcessorCount=1",
    "-XX:+UseSerialGC",
    "-Xmx96m",
    "-XX:-UsePerfData",
    "-Dfile.encoding=UTF-8",
]
BRIDGE = {
    "HFileWriterImpl": "public static byte[] probe(byte[] a,int i,int n,byte[] b,int j,int m){return getMinimumMidpointArray(a,i,n,b,j,m);}",
    "ByteBufferUtil": "",
    "IndexHelper": "",
    "BloomFilterSerializer": "",
    "OzoneConsts": "",
    "HddsClientUtils": "public static boolean probe(char c,boolean strict){return isSupportedCharacter(c,strict);}",
    "CorrelationAttributePartitioner": 'public static int probe(int h,int n){return new CorrelationAttributePartitioner("fixed").findIndex(h,n);}',
}
PACKAGES = {"parent": ("oldraw", "oldtap"), "fix": ("newraw", "newtap")}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def run(work, env, *cmd):
    return subprocess.run(
        cmd,
        env=env,
        cwd=work,
        timeout=60,
        check=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
    ).stdout


def generate(work, env, cache):
    data = (HERE / "sources.csv").read_bytes()
    check(sha(data) == SOURCES, "Unreviewed source manifest")
    files = []
    previous = {}
    for r in csv.DictReader(io.StringIO(data.decode())):
        folder = "fresh" if r["split"] == "fresh" else "validation"
        repo = cache / folder / r["repo"]
        name = Path(r["path"]).stem
        git = ["git", "-C", repo]
        if r["revision"] == "fix":
            parent = run(work, env, *git, "rev-parse", r["sha"] + "^").decode().strip()
            check(parent == previous[name], "Parent mismatch")
        else:
            previous[name] = r["sha"]
        raw = run(work, env, *git, "cat-file", "blob", r["sha"] + ":" + r["path"])
        check(sha(raw) == r["blob_sha256"], r["issue"] + " file mismatch")
        start, stop = int(r["first"]), int(r["last"])
        part = b"".join(raw.splitlines(keepends=True)[start - 1 : stop])
        check(sha(part) == r["span_sha256"], r["issue"] + " fragment mismatch")
        for package in PACKAGES[r["revision"]]:
            dest = work / package / (name + ".java")
            dest.parent.mkdir(exist_ok=True)
            interface = (
                " implements FlowFilePartitioner"
                if name == "CorrelationAttributePartitioner"
                else ""
            )
            head = (
                "package "
                + package
                + ";import java.util.*;import java.io.*;import java.nio.*;public final class "
                + name
                + interface
                + "{"
                + BRIDGE[name]
            )
            dest.write_bytes(head.encode() + b"\n" * (start - 1) + part + b"}\n")
            files.append(dest)
    for package in PACKAGES["parent"] + PACKAGES["fix"]:
        dest = work / package / "Host.java"
        dest.write_bytes(
            (HERE / "Host.java.in").read_bytes().replace(b"PACKAGE", package.encode())
        )
        files.append(dest)
    return files


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, default=Path("/tmp"))
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    java = shutil.which("java")
    check(java, "JDK 21 required")
    with tempfile.TemporaryDirectory(prefix="apache-slices-") as name:
        work = Path(name)
        env = {
            "PATH": os.environ["PATH"],
            "HOME": name,
            "TMPDIR": name,
            "LANG": "C.UTF-8",
            "GIT_NO_LAZY_FETCH": "1",
            "GIT_ALLOW_PROTOCOL": "none",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_NO_REPLACE_OBJECTS": "1",
            "GIT_TERMINAL_PROMPT": "0",
        }
        version = (
            run(
                work,
                env,
                java,
                *JVM,
                "-m",
                "jdk.compiler/com.sun.tools.javac.Main",
                "-version",
            )
            .decode()
            .strip()
        )
        check(version.split()[1].split(".")[0] == "21", "Use a JDK 21 compiler")
        print(version)
        sources = generate(work, env, args.cache.resolve())
        compile = [
            java,
            *JVM,
            "-m",
            "jdk.compiler/com.sun.tools.javac.Main",
            EXPORT,
            TREE,
            "-g",
            "-proc:none",
            "-encoding",
            "UTF-8",
            "-d",
            work,
            "-cp",
            work,
            "-sourcepath",
            work,
        ]
        run(
            work,
            env,
            *compile,
            *sources,
            HERE / "Tap.java",
            HERE / "Observe.java",
            HERE / "Matrix.java",
            HERE / "Consumers.java",
            HERE / "Ambiguity.java",
        )
        changes = run(work, env, java, *JVM, EXPORT, TREE, "-cp", work, "Observe")
        runargs = (java, *JVM, "--limit-modules=java.base", "-cp", work, "Matrix")
        first = run(work, env, *runargs)
        check(first == run(work, env, *runargs), "Nondeterministic output")
        for fname, text in [
            ("probes.csv", changes),
            ("examples.csv", first),
            ("matrix.csv", first),
            ("pairs.csv", first),
            ("lines.csv", first),
            ("consumers.csv", first),
            ("ambiguity.csv", first),
        ]:
            if fname != "probes.csv":
                prefix = (fname.split(".")[0] + ",").encode()
                text = b"".join(
                    x[len(prefix) :]
                    for x in text.splitlines(keepends=True)
                    if x.startswith(prefix)
                )
            rows = list(csv.DictReader(io.StringIO(text.decode())))
            check(
                rows
                and all(None not in row and None not in row.values() for row in rows),
                "Malformed " + fname,
            )
            if args.save:
                (HERE / fname).write_bytes(text)
            check((HERE / fname).read_bytes() == text, fname + " differs")
            print(fname, len(rows), "verified")


if __name__ == "__main__":
    main()
