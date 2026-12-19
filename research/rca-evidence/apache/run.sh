#!/usr/bin/env bash
# Run from apache or apache/validation. Use a separate, private cache for each.
set -euo pipefail
export LC_ALL=C.UTF-8
here="$(cd "$(dirname "$0")" && pwd)"
root="${1:?pass cache directory}"
mode="${2:-replay}"
mkdir -p "$root"
root="$(realpath "$root")"
if [[ "$mode" != replay && "$mode" != encode ]]; then exit 2; fi
if [[ "$mode" == encode ]]; then
    python "$here/build.py" "$root" >counts.txt
    python "$here/queries.py" "$root"
else
    PYTHONPATH="$here" python - "$root" <<'PY'
from build import HEADS
import subprocess,sys,pathlib
for repo in HEADS:
    path=pathlib.Path(sys.argv[1])/repo
    if not path.exists():
        subprocess.run(["git","clone","--single-branch","--no-checkout","https://github.com/apache/"+repo+".git",str(path)],check=True)
PY
fi
python "$here/verify.py" "$root" >verify.txt
python "$here/trees.py" "$root"
python "$here/extract.py" "$root"
g++ -std=c++17 -O3 -Wall -Wextra "$here/rank.cpp" -o "$root/rank"
"$root/rank" "$root" "$mode"
python "$here/evaluate.py" "$root" >metrics.txt
python "$here/expand.py" "$root" >expansion_summary.txt
python "$here/history.py" "$root" >history.txt
python "$here/protect.py" >protected.txt
head -8 protected.txt
