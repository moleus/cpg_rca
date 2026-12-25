"""Can check_core.py find an error at all? Each entry breaks one rule of the graph in a temporary copy; the random programs must then report missed methods.

usage: check_core_power.py [PROGRAMS] [SEED]
"""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FACTS, GRAPH = "flow/flowfacts.py", "flow/flowgraph.py"
BROKEN = [
    ("a jump out of a loop does not control the body", FACTS, "            self.end_loop(n, k, inner, exits)\n", "            pass\n"),
    ("an early exit does not control later statements", FACTS, "            ctrl = merge(ctrl, b)\n        self.block = outer", "        self.block = outer"),
    ("the first operand does not control the others", FACTS, "        if any(map(acts, others)):", "        if False:"),
    ("every assignment makes a new variable", FACTS,
     'if s is None or s.type != "expression_statement" or s.parent.id != self.home.get(x) or self.block != self.home.get(x) or self.lambdas:',
     'if s is None or s.type != "expression_statement" or self.lambdas:'),
    ("arguments do not reach parameters", GRAPH, "        if up and name in F.params:", "        if False:"),
    ("the conditions of a call are lost", GRAPH, "            if call:\n                self.conditions(c, call.ctrl, step, True)\n", ""),
    ("a writer does not ask why it runs", GRAPH, '            if place[0] == "F" and not self.constant_of_own_class(m, place[1][0], atoms, ctrl):', "            if False:"),
    ("the conditions of a return are lost", GRAPH, "            self.conditions(mid, d.ctrl, cost, False)\n\n    def go_X", "\n    def go_X"),
]


def main():
    programs, seed = (sys.argv[1:] + ["40", "3"][len(sys.argv) - 1:])[:2]
    silent = 0
    for name, file, old, new in BROKEN:
        with tempfile.TemporaryDirectory() as tmp:
            for part in ("flow", "scale"):
                (Path(tmp) / part).mkdir()
                for x in (HERE.parent / part).glob("*.py"):
                    shutil.copy(x, Path(tmp) / part / x.name)
            text = (Path(tmp) / file).read_text()
            if text.count(old) != 1:
                raise SystemExit(f"{name}: the place is not found in {file}")
            (Path(tmp) / file).write_text(text.replace(old, new))
            done = subprocess.run([sys.executable, str(Path(tmp) / "flow" / "check_core.py"), programs, seed], capture_output=True, text=True)
        last = done.stdout.strip().split("\n")[-1] if done.stdout.strip() else done.stderr[-300:]
        silent += done.returncode == 0
        print(f"{name}: {last.rsplit('; ', 1)[-1]}", flush=True)
    print(f"broken rules {len(BROKEN)}, not noticed {silent}")


if __name__ == "__main__":
    main()
