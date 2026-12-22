#!/bin/bash
set -euo pipefail
test "$PWD" = "$ST" && test "$ST" != "$R" || exit 1
test "$ATLAS_INTAKE" = twentysecond && test "$T" = whole/results/twentysecond || exit 1
test "$D" = "$W/prospective-twentysecond"
test "$(cat "$D/replay.commit")" = "$1"
git -C "$R" merge-base --is-ancestor "$1" FETCH_HEAD
git -C "$R" show "$1:research/graph-atlas/$T/receipts.csv" |cmp - "$T/receipts.csv"
sha256sum --quiet -c "$T"/{export,seal}.sha256 "$D/reproduced.sha256"
for n in graphs.csv methods.tsv.xz;do cmp "$T/$n" "$RUN/confirm/$n";done
for n in scope22 evaluate20 evaluate22 test_eval22;do cmp "whole/$n.py" "$R/whole/$n.py";done
python3 -Bm whole.test_eval22 "$W"
for r in $(cut -d, -f2 results/twentysecond-pairs.csv|tail -n +2|sort -u);do
 python3 -Bm whole.scope22 "$W" "$r" "$1"
done
python3 -Bm whole.evaluate22 "$W" "$1"
