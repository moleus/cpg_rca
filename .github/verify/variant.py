"""Temporary: a copy of the frozen original code with small changes, one per name. python variant.py SOURCE OUT NAME ..."""
import re
import shutil
import sys
from pathlib import Path

CHANGES = {
    # sums of costs are exact, so that ties do not depend on rounding
    "sums": [("flow/flowgraph.py", "class Gathered:", "math = __import__('types').SimpleNamespace(log2=lambda n, f=math.log2: round(f(n) * 2 ** 38) / 2 ** 38)\n\n\nclass Gathered:")],
    # type arguments of a file without methods are kept
    "empty": [("flow/flowfacts.py", "    if not n:\n        return [], {}, {}, {}, {}, set(), set(), {}, {}, set(), set()\n", "")],
    # what stands before a line is looked at once for each value of `up`
    "up": [("flow/flowgraph.py", "self.before.setdefault(mid, [])", "self.before.setdefault((mid, up), [])")],
    # what the language runs is no call number -1
    "minus": [("flow/flowgraph.py", "ts = ts[i] if ts and i < len(ts) else ()", "ts = ts[i] if ts and 0 <= i < len(ts) else ()")],
    # the right side of an assignment is read once
    "once": [("flow/flowfacts.py", "                atoms = atoms | self.uses(left) | self.converted(n)\n            self.visit(right, ctrl)\n",
              "                atoms = atoms | self.uses(left) | self.converted(n)\n")],
}
source, out, *names = sys.argv[1:]
names = " ".join(names).split()
shutil.rmtree(out, ignore_errors=True)
shutil.copytree(source, out)
for name in names:
    for file, old, new in CHANGES[name]:
        path = Path(out) / file
        text = path.read_text()
        assert text.count(old) == 1, (name, text.count(old))
        path.write_text(text.replace(old, new))
