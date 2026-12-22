#!/bin/bash
# ST is separate from the publisher. Keep scope, target and audit files outside T.
set -euo pipefail
test "$PWD" = "$ST" && test "$ST" != "$R" || exit 1
test "$ATLAS_INTAKE" = twentysecond
test "$T" = whole/results/twentysecond
test "$D" = "$W/prospective-twentysecond"
(cd "$R";sha256sum --quiet -c results/twentysecond-lock.sha256)
sha256sum --quiet -c "$U/reader.sha";(cd "$WHOLE_CLASSES";sha256sum --quiet -c "$U/classes.sha")
for name in targets.tsv.gz receipts.csv eligibility.csv masks.csv;do test ! -f "$T/$name";done
for view in prior all;do
 test "$(find "$D/graphs-$view" -name '*.all.json'|wc -l)" = 10
 test "$(find "$D/graphs-$view" -name '*.all.tsv.gz'|wc -l)" = 10
done
python3 -Bm whole.checkpoint22 "$W" checkpoint_full
python3 -Bm atlas.check22 "$W" graphs
if [ ! -e "$D/eligibility.csv" ];then python3 -Bm atlas.ninth "$W" prior;fi
for name in root-counts streams;do
 cp -n "$D/$name.csv" "$T/"
 cmp "$D/$name.csv" "$T/$name.csv"
done
(cd whole;python3 -B ninth_replay.py --twentysecond --extract "$W" --features-only)
test ! -e "$T/targets.tsv.gz"
perl atlas/file_graph.pl --twentysecond "$W/twentysecond" >"$T/file-graph.csv"
cp "$U/classes.sha" "$T/classes.sha256"
cp "$U/reader.sha" "$T/reader.sha256"
sha256sum "$T"/{graphs.csv,methods.tsv.xz,streams.csv,root-counts.csv,source-content.csv,file-graph.csv,quality.csv,checkpoint_full.csv,classes.sha256,reader.sha256} >"$T/export.sha256"
sha256sum --quiet -c "$T/export.sha256"
echo READY_FOR_FREEZE
