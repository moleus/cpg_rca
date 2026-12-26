#!/usr/bin/env python3
"""Which cause explains each reduced program: the error that is gone when only the trial correction of this cause is in the graph.

attribute.py FOLDER OUT.json      FOLDER: the lines of fuzz.py run ... shrink=N"""

import json
import os
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent


def programs(folder):
    out = []
    for f in sorted(Path(folder).rglob("*.jsonl")):
        out += [r for r in map(json.loads, open(f)) if r.get("small")]
    return out


def errors(folder):
    """Runs with FUZZ_FLOW: the numbers of the programs that still show their error."""
    import fuzz
    import prune
    from javafacts import M_NAME
    left = []
    for i, r in enumerate(programs(folder)):
        e = r["error"]
        try:
            q = fuzz.Program(r["small"])
            if e["what"] == "lost":
                good = next(g for g, ks in q.marks.items() if e["mark"] in ks) in q.slice()
            else:
                main = next(m for m in range(q.snap.n) if q.snap.m(m)[M_NAME] == "main" and q.snap.path(m)[:-5].replace("/", ".") == q.main)
                good = q.enters[e["id"]] in prune.possible(q.graph, [main], ())
        except Exception:
            good = False
        if not good:
            left.append(i)
    print(json.dumps(left))


def main():
    if sys.argv[1] == "errors":
        return errors(sys.argv[2])
    from trial import EDITS
    rows, causes = programs(sys.argv[1]), sorted({e[0] for e in EDITS})
    explained = {i: [] for i in range(len(rows))}

    def left(*which):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, str(HERE / "trial.py"), tmp + "/t", *map(str, which)], check=True, capture_output=True)
            p = subprocess.run([sys.executable, __file__, "errors", sys.argv[1]], env={**os.environ, "FUZZ_FLOW": tmp + "/t/flow"}, capture_output=True, text=True)
            return set(json.loads(p.stdout.strip().split("\n")[-1]))
    now = left(0)                                          # no such cause: the graph as it is
    for cause in causes:
        for i in now - left(cause):
            explained[i].append(cause)
    whole = left()
    kind = lambda i: "gone in this version" if i not in now else "+".join(map(str, explained[i])) if explained[i] else "several causes together" if i not in whole else "NOT EXPLAINED"
    names = [kind(i) for i in range(len(rows))]
    json.dump({"count": Counter(names), "unexplained": [rows[i] for i in range(len(rows)) if names[i] == "NOT EXPLAINED"]}, open(sys.argv[2], "w"), indent=1)
    print(Counter(names))


if __name__ == "__main__":
    main()
