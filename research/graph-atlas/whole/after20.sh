#!/bin/bash
# Secondary analyses are enabled only by a sealed and replayed pair of rankings.
set -euo pipefail
test "$PWD" = "$ST" && test "$ST" != "$R" || exit 1
test "$ATLAS_INTAKE" = twentieth && test "$T" = whole/results/twentieth || exit 1
test "$D" = "$W/prospective-twentieth"
test "$(cat "$D/replay.commit")" = "$1"
git -C "$R" merge-base --is-ancestor "$1" FETCH_HEAD
git -C "$R" show "$1:research/graph-atlas/$T/receipts.csv" |cmp - "$T/receipts.csv"
sha256sum --quiet -c "$T"/{export,seal}.sha256 "$D/reproduced.sha256"
for n in graphs.csv methods.tsv.xz;do cmp "$T/$n" "$RUN/confirm/$n";done
for n in scope20 evaluate20 test_eval20;do cmp "whole/$n.py" "$R/whole/$n.py";done
python3 -Bm whole.test_eval20 "$W"
for r in $(cut -d, -f2 results/twentieth-pairs.csv|tail -n +2|sort -u);do
 python3 -Bm whole.scope20 "$W" "$r" "$1"
done
python3 -Bm whole.evaluate20 "$W" "$1"
