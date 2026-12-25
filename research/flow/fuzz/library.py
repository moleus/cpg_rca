#!/usr/bin/env python3
"""The type that the graph gives to the result of a library call, against the JDK.

library.py [all]      runs Library.java, writes one call of every method and compares FlowGraph.typed with the real result; all: also the methods without a type"""

import os
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
FLOW = Path(os.environ.get("FUZZ_FLOW", HERE.parent))
sys.path[:0] = [str(FLOW), str(FLOW.parent / "scale")]
import flowfacts  # noqa: E402
import javafacts  # noqa: E402
from flowgraph import FlowGraph  # noqa: E402
from javafacts import M_NAME  # noqa: E402
from snapshot import Snapshot  # noqa: E402

HEAD = """import java.util.*; import java.util.function.*; import java.util.stream.*; import java.util.concurrent.*; import java.util.concurrent.atomic.*; import java.lang.reflect.*;
import java.math.*; import java.io.*; import java.util.regex.*; import java.nio.*; import java.nio.file.*; import java.lang.ref.*;
class Item {}
class Key {}
class Third {}
class Main {
"""


def show(name, args):
    return name.split(".")[-1] + ("<" + ",".join(show(a[0], a[1]) for a in args) + ">" if args else "")


def main():
    text = subprocess.run(["java", str(HERE / "Library.java")], capture_output=True, text=True, check=True).stdout
    rows = [x.split("\t") for x in sorted(set(text.rstrip("\n").split("\n")))]
    lines = []
    for i, (cls, static, name, params, _) in enumerate(rows):
        given = [re.sub(r"^Object$", "Third", re.sub(r"\?\w+", "Third", p)) for p in params.split(";") if p]
        lines.append("static void f%d(%s x%s) { %s.%s(%s); }" % (i, cls, "".join(", %s p%d" % (p, k) for k, p in enumerate(given)), cls.split("<")[0] if static else "x", name,
                                                                ", ".join("p%d" % k for k in range(len(given)))))
    source = (HEAD + "\n".join(lines) + "\n}\n").encode()
    snap = Snapshot([("Main.java", javafacts.parse(source))])
    snap.build(False)
    graph = FlowGraph(snap, [flowfacts.parse(source)])
    methods = {snap.m(m)[M_NAME]: m for m in range(snap.n)}
    right, unknown, wrong = 0, defaultdict(set), []
    for i, (cls, _, name, params, real) in enumerate(rows):
        got = show(*graph.typed(methods["f%d" % i], "#0")[:2])
        if "?" in real and (not got or "?" in real.split("<")[0] or got.split("<")[0] == real.split("<")[0]):
            continue                                          # a type variable of the method itself
        if not got:
            unknown[cls.split("<")[0]].add("%s: %s" % (name, real))
        elif got in (real, real.split("<")[0]):
            right += 1
        else:
            wrong.append("  %s.%s(%s): %s, the JDK gives %s" % (cls, name, params, got, real))
    print("results: right %d, unknown %d, other than in the JDK %d" % (right, sum(map(len, unknown.values())), len(wrong)))
    print("\n".join(wrong))
    if "all" in sys.argv:
        for cls, names in unknown.items():
            print("unknown", cls, "; ".join(sorted(names)))


if __name__ == "__main__":
    main()
