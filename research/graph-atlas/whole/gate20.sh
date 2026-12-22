#!/bin/bash
# ST is separate from the publisher. Keep scope, target and audit files outside T.
set -euo pipefail
test "$PWD" = "$ST" && test "$ST" != "$R" || exit 1
test "$ATLAS_INTAKE" = twentieth
test "$T" = whole/results/twentieth
test "$D" = "$W/prospective-twentieth"
(cd "$R";sha256sum --quiet -c results/twentieth-lock.sha256)
sha256sum --quiet -c "$U/reader.sha";sha256sum --quiet -c "$Z/classes.sha"
for name in targets.tsv.gz receipts.csv eligibility.csv masks.csv;do test ! -f "$T/$name";done
for view in prior all;do
 test "$(find "$D/graphs-$view" -name '*.all.json'|wc -l)" = 39
 test "$(find "$D/graphs-$view" -name '*.all.tsv.gz'|wc -l)" = 39
done
python3 -Bm whole.checkpoint20 "$W" checkpoint39
python3 -Bm atlas.check20 "$W" graphs
if [ ! -e "$D/eligibility.csv" ];then python3 -Bm atlas.ninth "$W" prior;fi
for name in root-counts streams;do
 cp -n "$D/$name.csv" "$T/"
 cmp "$D/$name.csv" "$T/$name.csv"
done
(cd whole;python3 -B ninth_replay.py --twentieth --extract "$W" --features-only)
test ! -e "$T/targets.tsv.gz"
perl atlas/file_graph.pl --twentieth "$W/twentieth" >"$T/file-graph.csv"
cp "$U/reader.sha" "$T/reader.sha256"
sha256sum "$T"/{graphs.csv,methods.tsv.xz,streams.csv,root-counts.csv,source-content.csv,file-graph.csv,quality.csv,checkpoint39.csv,reader.sha256} >"$T/export.sha256"
sha256sum --quiet -c "$T/export.sha256"
echo READY_FOR_FREEZE
