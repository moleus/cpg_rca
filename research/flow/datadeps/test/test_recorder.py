"""The recorder must give exactly the pairs that recorder/Main.java announces, and the program must behave as without it. python test_recorder.py TOOLS WORK"""

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import record
from cases import ASM


def main():
    tools, work = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    work.mkdir(parents=True, exist_ok=True)
    source = HERE / "recorder/Main.java"
    want = set()
    for line in source.read_text().split("\n"):
        if "//" in line:
            for kind, w, r, name in re.findall(r"PAIR (\w) (\S+) (\S+)(?: ([\w$]+))?", line.split("//", 1)[1]):
                want.add((kind, w, r, name))
    bad = 0
    version = re.search(r"\d+", subprocess.run(["javac", "-version"], capture_output=True, text=True).stdout).group()
    for release in ("8", str(min(17, int(version)))):
        run = lambda *a: subprocess.run([str(x) for x in a], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
        c, i = work / ("c" + release), work / ("i" + release)
        print(run("javac", "-nowarn", "-g", "-XDstringConcat=inline", "--release", release, "-d", c, source)[-300:])
        plain = run("java", "-cp", c, "Main")
        print(run("java", *ASM, "-cp", tools / "tool", "Instrument", "data", i, work / "table", f"P:{c}"))
        out = run("java", f"-Xbootclasspath/a:{tools / 'boot.jar'}", "-cp", f"{i}:{tools / 'driver'}", "RunMain", "Main", work / "out")
        if plain != out or "done" not in out:
            bad += 1
            print("DIFFERENT OUTPUT", plain, out)
        rows, _, _ = record.table(work / "table")
        r = record.output(work / "out")
        via = {v: (rows[k], rows[f]) for v, k, f in r["via"]}
        got = set()
        for w, x in r["data"]:
            reader, field = (via[x][0], via[x][1]) if x in via else (rows[x], rows[x])
            kind = field[0][0]
            if kind != "V" and w < 2:
                continue
            writer = (via[w][0] if w in via else rows[w]) if kind != "V" else None
            a, b = writer and writer[2], reader[2]
            if a != b:
                got.add((kind, a or "-", b, field[5].rsplit(".", 1)[-1] if kind in "FSV" else ""))
        got = {x for x in got if x[3] not in ("names", "index", "cells")}
        print("release", release, "missing", sorted(want - got), "unexpected", sorted(got - want))
        bad += want != got
        edges = {(rows[u][2] if u else "-", rows[v][2]) for u, v in r["calls"]}
        for e in (("main", "poke"), ("captured", "<init>"), ("main", "run"), ("run", "addTotal"), ("<init>", "start"), ("main", "getLate")):
            if e not in edges:
                bad += 1
                print("no call", e)
        if ("<init>", "captured") in edges:
            bad += 1
            print("a call from the constructor that failed")
    print("OK" if not bad else f"{bad} PROBLEMS")
    return bad


if __name__ == "__main__":
    sys.exit(bool(main()))
