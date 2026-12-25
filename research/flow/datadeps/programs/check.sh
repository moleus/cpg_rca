#!/bin/sh
# Prove the marks of the programs by execution, then check the graph: check.sh PYTHON [FLOW_DIR]
set -e
here=$(cd "$(dirname "$0")" && pwd)
flow=${2:-$here/../..}
work=$(mktemp -d)
cp -R "$here"/D* "$work"
cp "$here/../../cases/run_cases.py" "$work"
"$1" "$work/run_cases.py" || true
"$1" - "$work" "$flow" <<'PY'
import sys
from pathlib import Path
work, flow = Path(sys.argv[1]), Path(sys.argv[2]).resolve()
sys.path[:0] = [str(flow), str(flow.parent / "scale")]
import check_cases
for folder in sorted(p for p in work.iterdir() if p.is_dir() and p.name.startswith("D")):
    marks, lost, extra, guessed = check_cases.check(folder)
    print(f"{folder.name:45s} {'LOST ' + str(lost) if lost else 'pass'}{'  forgotten update ' + str(guessed) if guessed else ''}{'  extra ' + str(extra) if extra else ''}")
PY
rm -rf "$work"
