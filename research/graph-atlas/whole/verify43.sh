#!/usr/bin/env bash
# Read-only offline checks from research/graph-atlas. Raw exports are optional.
set -euo pipefail
export PYTHONPATH="$PWD:$PWD/whole${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONHASHSEED=0 GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
test -f whole/report43.py
temp=$(mktemp -d)
trap 'rm -f -- "$temp/report.html" && rmdir "$temp"' EXIT
prove atlas/{flow43,depth43,writer_opportunities,cloud_scratch,changes44,operations46}.t
for s in changes44 operations46
do
  perl "atlas/$s.pl" | cmp - "results/$s-summary.csv"
done
python3 -B whole/paired44_46.py | cmp - results/paired44-46.csv
python3 -Bm whole.service_loss43 | cmp - whole/results/service-quality/loss43-summary.csv
for c in comparison load inventory
do
  python3 -B whole/quality_links43.py "$c" | cmp - "results/quality43-$c.csv"
done
for f in whole/results/cuts43/checkpoints/*.csv
do
  name=$(basename "$f" .csv)
  python3 -B whole/progress43.py "${name%-*}" "${name#*-}" | cmp - "$f"
done
for table in ablations variables calls joint
do
  python3 -B whole/summarize43.py "$table" | cmp - "results/cuts43-$table.csv"
done
python3 -B whole/report43.py > "$temp/report.html"
node whole/test_report43.cjs "$temp/report.html"
echo 'Verified the public ledgers for experiments 43–46.'
