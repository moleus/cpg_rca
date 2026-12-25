"""Run the slicer on the conformance cases: every CAUSE method must be in the slice of the LOG line, no NOT method may be in it."""

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent / "scale")]

import flowfacts
import javafacts
from flowgraph import FlowGraph
from javafacts import M_END, M_NAME, M_START
from snapshot import Snapshot


def owner(snap, path, line):
    """Innermost method that holds the line."""
    inside = [m for m in range(snap.n) if snap.path(m) == path and snap.m(m)[M_START] <= line <= snap.m(m)[M_END]]
    return max(inside, key=lambda m: (snap.m(m)[M_START], -snap.m(m)[M_END]), default=None)


def check(folder):
    sources = {str(p.relative_to(folder)): p.read_bytes() for p in sorted(folder.rglob("*.java")) if p.relative_to(folder).parts[0] != "lib"}     # lib/ is compiled only: the graph has no text of a library
    snap = Snapshot([(p, javafacts.parse(s)) for p, s in sources.items()])
    snap.build(False)
    graph = FlowGraph(snap, [flowfacts.parse(s) for s in sources.values()])
    marks = {"LOG": [], "CAUSE": [], "NOT": []}
    for path, s in sources.items():
        for i, line in enumerate(s.decode().split("\n"), 1):
            m = re.search(r"//\s*(LOG|CAUSE|NOT)\b(?!\w)", line)
            if m:
                marks[m.group(1)].append((path, i, owner(snap, path, i)))
    cost = graph.slice([(m, line, True, 0.0) for _, line, m in marks["LOG"] if m is not None])
    name = lambda m: snap.type_facts(snap.m_type[m])[0] + "." + snap.m(m)[M_NAME] if m is not None else "?"
    texts = {p: s.decode().split("\n") for p, s in sources.items()}
    held = lambda path, line: any(re.search(r"\b%s\b" % re.escape(x), texts[path][line - 1]) and snap.files[snap.types[t][0]][0] == path for t, x in graph.fields)
    lost = [f"{name(m)}:{line}" for path, line, m in marks["CAUSE"] if (m not in cost if m is not None else not held(path, line))]
    extra = [f"{name(m)} ({cost[m]:.1f})" for _, line, m in marks["NOT"] if m in cost]
    silent = graph.silent()
    guessed = [f"{name(m)} ({silent[m]:.1f})" for _, line, m in marks["CAUSE"] if m not in cost and m in silent]
    return marks, lost, extra, guessed


def main():
    total = [0] * 5
    for folder in sorted(p for p in (HERE / "cases").iterdir() if p.is_dir()):
        if len(sys.argv) > 1 and not any(folder.name.startswith(x) for x in sys.argv[1:]):
            continue
        marks, lost, extra, guessed = check(folder)
        total = [a + b for a, b in zip(total, (len(marks["CAUSE"]), len(lost), len(marks["NOT"]), len(extra), len(guessed)))]
        if lost or extra or not marks["LOG"]:
            print(f"{folder.name:45s} lost {lost}  forgotten update {guessed}  extra {extra}" + ("" if marks["LOG"] else "  NO LOG LINE"))
    print(f"causes {total[0]}, lost {total[1]}, of them reached as a forgotten update {total[4]}; unrelated {total[2]}, taken by mistake {total[3]}")
    return total[1]


if __name__ == "__main__":
    sys.exit(bool(main()))
