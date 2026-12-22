#!/bin/bash
# Called in the scratch reader only, after both full graph passes.
set -euo pipefail
test "$PWD" = "$ST" && test "$ST" != "$BASE19" || exit 1
test "$ATLAS_INTAKE" = nineteenth
test ! -f "$T/targets.tsv.gz"
for view in prior all;do
 test "$(find "$D/graphs-$view" -name '*.all.json'|wc -l)" = 70
 test "$(find "$D/graphs-$view" -name '*.all.tsv.gz'|wc -l)" = 70
done
python3 -Bm atlas.check19 "$W" graphs
if [ ! -e "$D/eligibility.csv" ];then python3 -Bm atlas.ninth "$W" prior;fi
perl atlas/ninth_gate.pl --nineteenth "$D" > "$D/intake-gate.csv"
python3 -Bm atlas.check19 "$W" eligibility
for name in eligibility root-counts streams masks families intake-gate;do
 cp -n "$D/$name.csv" "$T/"
 cmp "$D/$name.csv" "$T/$name.csv"
done
perl atlas/ninth_gate.pl --nineteenth "$T"|cmp - "$T/intake-gate.csv"
(cd whole;python3 -B ninth_replay.py --nineteenth --extract "$W" --features-only)
test ! -e "$T/targets.tsv.gz"
sha256sum "$T"/{graphs.csv,methods.tsv.xz,streams.csv,eligibility.csv,root-counts.csv,masks.csv,families.csv,source-content.csv} >"$T/export.sha256"
sha256sum --quiet -c "$T/export.sha256"
echo READY_FOR_FREEZE
