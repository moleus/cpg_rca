#!/usr/bin/env python3
"""Does the check find errors? Put a known error into a copy of the graph code and see whether the random programs report it.

faults.py KEPT PART PARTS OUT.jsonl [seconds=N]

KEPT: programs with the answers of their runs (fuzz.py run ... keep=KEPT). Two kinds of errors: NAMED ones, written by hand, and one deleted statement of
flowfacts.py, flowgraph.py or prune.py. For every error: `harm` is the number of programs where the graph loses a method that it had before, `found` the number of
programs where the check reports a new error. A deleted statement without harm changes nothing here, or only adds methods."""

import ast
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
FLOW = Path(os.environ.get("FUZZ_FLOW", HERE.parent))
NAMED = [
    ("conditions are ignored", "flowgraph.py", "        for k in ctrl:\n            self.push((\"Q\", mid, k, up), cost + STEP[\"ctrl\"])", "        return"),
    ("field writes are ignored", "flowgraph.py", "        for w in F.writes:\n            p = self.place(mid, w.recv, w.name)\n            if p:\n                self.note(", "        for w in ():\n            p = None\n            if p:\n                self.note("),
    ("array stores are ignored", "flowfacts.py", "            self.stores.append((r, atoms, ctrl, line))", "            pass"),
    ("exceptions are ignored", "flowgraph.py", "        if any(self.raises(t) for t in ts):", "        if False:"),
    ("arguments do not reach parameters", "flowgraph.py", "            if args:\n                step = cost + STEP[\"caller\"]", "            if False:\n                step = cost + STEP[\"caller\"]"),
    ("overrides are not targets", "flowgraph.py", "            return self.versions(tid, ms[0])", "            return ms"),
    ("nobody asks why a method runs", "flowgraph.py", "    def go_E(self, cost, mid):\n", "    def go_E(self, cost, mid):\n        return\n"),
    ("a change by a called method is ignored", "flowgraph.py", "                if self.fills(t, k):", "                if False:"),
    ("conditions of a call that enters a method are ignored", "flowgraph.py", "                self.conditions(c, call.ctrl, step, True)\n                self.preceding(c, call.line, step, True)", "                self.preceding(c, call.line, step, True)"),
    ("jumps and throws before a line are ignored", "flowgraph.py", "                self.preceding(c, call.line, step, True)\n", ""),
    ("implicit constructor parts are ignored", "flowgraph.py", "                    self.implicit[c] += parts", "                    pass"),
    ("pruning: library callbacks are ignored", "prune.py", "        for g in groups - called:", "        for g in ():"),
    ("pruning: static initializers are ignored", "prune.py", "                front += load.first.get(t, [])", "                pass"),
    ("pruning: a new object makes only its own class", "prune.py", "        for u in graph.line(t):\n            if u not in made:", "        for u in [t]:\n            if u not in made:"),
    ("pruning: objects read from a stream are ignored", "prune.py", "            for t in graph.serial:", "            for t in ():"),
    ("pruning: overrides of new objects are ignored", "prune.py", "            front += graph.entries(t) ", "            pass  # front += graph.entries(t) "),
]


def mutants():
    """(name, file, new text) of every error."""
    for name, file, old, new in NAMED:
        s = (FLOW / file).read_text()
        yield ("named: " + name, file, s.replace(old, new, 1) if s.count(old) else None)
    found = []
    for file in ("flowfacts.py", "flowgraph.py", "prune.py"):
        s = (FLOW / file).read_text()
        lines = s.split("\n")
        for f in ast.walk(ast.parse(s)):
            if isinstance(f, ast.FunctionDef):
                for n in ast.walk(f):
                    if isinstance(n, (ast.Expr, ast.Assign, ast.AugAssign, ast.If, ast.For, ast.Return)) and not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)):
                        first = lines[n.lineno - 1]
                        if first[:n.col_offset].strip():
                            continue                               # not alone on its line
                        text = lines[:n.lineno - 1] + [" " * n.col_offset + "pass"] + lines[n.end_lineno:]
                        found.append(("%s:%d %s" % (file, n.lineno, first.strip()[:90]), file, "\n".join(text)))
    random.Random(1).shuffle(found)
    yield from found


def replay(flow, kept, out):
    p = subprocess.run([sys.executable, str(HERE / "fuzz.py"), "replay", kept, "out=" + out, "most=150"], env={**os.environ, "FUZZ_FLOW": str(flow)}, capture_output=True, text=True, timeout=1200)
    return {r["seed"]: r for r in map(json.loads, open(out))} if p.returncode == 0 else None


def cases(flow):
    p = subprocess.run([sys.executable, str(flow / "check_cases.py")], capture_output=True, text=True, timeout=600)
    last = p.stdout.strip().split("\n")[-1]
    return set(x.split()[0] for x in p.stdout.split("\n") if x and "lost [" in x and "lost []" not in x) if last.startswith("causes") else None


def main():
    kept, part, parts, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), open(sys.argv[4], "a")
    until = time.time() + float(dict(x.split("=") for x in sys.argv[5:]).get("seconds", 600))
    with tempfile.TemporaryDirectory() as tmp:
        good, known = replay(FLOW, kept, tmp + "/base"), cases(FLOW)
        for i, (name, file, text) in enumerate(mutants()):
            if i % parts != part:
                continue
            if time.time() > until:
                break
            row = {"name": name, "programs": len(good)}
            if text is None:
                row["state"] = "the place is not in this version"
            else:
                flow = Path(tmp) / "m" / "flow"
                shutil.rmtree(Path(tmp) / "m", ignore_errors=True)
                shutil.copytree(FLOW, flow)
                shutil.copytree(FLOW.parent / "scale", flow.parent / "scale")
                (flow / file).write_text(text)
                try:
                    bad, lost = replay(flow, kept, tmp + "/bad"), cases(flow)
                except subprocess.TimeoutExpired:
                    bad, lost = None, None
                if bad is None:
                    row["state"] = "crash"
                else:
                    pairs = [(good[s], bad[s]) for s in good if s in bad and "crash" not in good[s]]
                    broken = [b for _, b in pairs if "crash" in b]
                    pairs = [(a, b) for a, b in pairs if "crash" not in b]
                    row.update(state="ok", crashes=len(broken), harm=sum(bool(set(a["slice"]) - set(b["slice"]) or set(a["possible"]) - set(b["possible"])) for a, b in pairs),
                               found=sum(bool(set(b["lost"]) - set(a["lost"]) or set(b["dead"]) - set(a["dead"])) for a, b in pairs),
                               cases=None if lost is None else len(lost - known))
            out.write(json.dumps(row) + "\n")
            out.flush()


if __name__ == "__main__":
    main()
