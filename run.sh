#!/usr/bin/env bash
# usage: run.sh <source dir> <label>   (graphs and traces must already be in work/)
set -euo pipefail
src=$1; label=$2
rm -rf "work/out-$label"
(cd "$src" && python builder.py --services-dir "$OLDPWD/work/services" --output-dir "$OLDPWD/work/out-$label" -v) > "work/builder-$label.log" 2>&1
grep -E 'WARNING|ERROR|Traceback' "work/builder-$label.log" || echo "builder log: no warnings or errors"
python check.py "$src" "work/out-$label" work/traces "work/result-$label.json"
