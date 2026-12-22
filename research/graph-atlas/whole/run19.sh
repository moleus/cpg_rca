#!/bin/bash
# Run from the atlas checkout. Scratch ST is prepared with stage19.py and register19.py.
set -euo pipefail
test "$PWD" = "$BASE19" && test "$ST" != "$BASE19" || exit 1
test "$T" = whole/results/nineteenth && test "$D" = "$W/prospective-nineteenth" || exit 1
test "$ATLAS_INTAKE" = nineteenth
echo 'a828ab545b96b3d40e78ca1d19d28f7b0d070c48dcaa6604d25b65701ebd93da  results/nineteenth-lock.sha256' |sha256sum --quiet -c -
sha256sum --quiet -c results/nineteenth-lock.sha256
test -f "$ST/$T/export.sha256"
if [ "$1" = freeze ];then
 sha256sum whole/{stage19,register19,compiler19,parser19,source19,predict19,evaluate19,evidence19,mass19,test_intake19,stages19}.py whole/{gate19,run19}.sh whole/FourteenthParser.java atlas/{fourteenth_parser.py,project_rank.pl,ninth_gate.pl,recent_stages.pl,query_lines.pl} > "$ST/$T/engine.sha256"
fi
sha256sum --quiet -c "$ST/$T/engine.sha256"
# Require a published, fetched commit with every registered receipt before proceeding.
verify_checkpoint(){
 local revision="$1"
 test "$(git -C "$BASE19" rev-parse "$revision^{commit}")" = "$revision"
 git -C "$BASE19" merge-base --is-ancestor "$revision" HEAD
 git -C "$BASE19" merge-base --is-ancestor "$revision" FETCH_HEAD
 shift
 for item in "$@"; do
  git -C "$BASE19" show "$revision:research/graph-atlas/$item" |cmp - "$item"
 done
}
cd "$ST"
export PYTHONPATH="$ST:$ST/whole:${SITE19:-/workspace/atlas8/lib313}"
export RUN="$H"
sha256sum --quiet -c "$T/export.sha256"
if [ "$1" = freeze ];then
 sha256sum atlas/{ninth_graph,ninth,check19,body19,predict19,sets,typed,ancestry,scenarios,variable_census}.py atlas/{ninth_gate,recent_stages}.pl whole/ninth_replay.py >"$T/reader.sha256"
fi
sha256sum --quiet -c "$T/reader.sha256"
for n in whole/{source19,parser19,predict19,mass19,evidence19,evaluate19,test_intake19,stages19}.py;do cmp "$n" "$BASE19/$n";done
inputs=("$T"/{reader,engine,export}.sha256 "$T"/{graphs,streams,parser,parser-recovery,eligibility,masks,families,root-counts,source-content}.csv "$T/methods.tsv.xz" "$T/evidence/observations.csv")
sealed=("$T"/{predictions,ranks,pathmass,channels,compiler,marks,recovered,body}.csv)
case "$1" in
 freeze)
  test ! -f "$T/targets.tsv.gz";test ! -f "$T/predictions.csv"
  python3 -Bm whole.test_intake19 "$W"
  sha256sum "${inputs[@]}" > "$D/freeze.sha256"
  ;;
 seal)
  verify_checkpoint "$2" "${inputs[@]}"
  sha256sum --quiet -c "$D/freeze.sha256"
  test ! -f "$T/targets.tsv.gz"
  python3 -Bm atlas.predict19 "$W" prepare
  python3 -Bm atlas.predict19 "$W" prepare
  if ! test -f "$BODY_CACHE/nineteenth/source.csv";then python3 -Bm atlas.body19 "$W";fi
  cp -n "$BODY_CACHE/nineteenth/source.csv" "$T/body.csv"
  cmp "$BODY_CACHE/nineteenth/source.csv" "$T/body.csv"
  WHOLE_CLASSES="$H/check/classes:$WHOLE_CLASSES" python3 -Bm whole.mass19 "$W"
  python3 -Bm whole.predict19 "$W" seal
  sha256sum "${sealed[@]}" >"$T/seal.sha256"
  sha256sum "$BODY_CACHE/nineteenth-observed.gz" "$BODY_CACHE/nineteenth/"{*.npz,source.csv} "$D/credits/"*.json* >"$D/cache.sha256"
  test "$(wc -l < "$T/predictions.csv")" = 981
  sha256sum --quiet -c "$D/freeze.sha256" "$T/seal.sha256" "$D/cache.sha256"
  ;;
 replay)
  verify_checkpoint "$2" "${inputs[@]}" "${sealed[@]}" "$T/seal.sha256"
  sha256sum --quiet -c "$D/freeze.sha256" "$T/seal.sha256" "$D/cache.sha256"
  test ! -f "$T/targets.tsv.gz"
  python3 -Bm whole.predict19 "$W" replay
  sha256sum "$D/reproduced/"*.npz > "$D/reproduced.sha256"
  test "$(wc -l < "$D/reproduced.sha256")" = 70
  sha256sum --quiet -c "$D/reproduced.sha256" "$T/seal.sha256" "$D/cache.sha256"
  echo "$2" >"$D/replay.commit"
  ;;
 audit)
  test "$(cat "$D/replay.commit")" = "$2"
  verify_checkpoint "$2" "${inputs[@]}" "${sealed[@]}" "$T/seal.sha256"
  sha256sum --quiet -c "$D/freeze.sha256" "$T/seal.sha256" "$D/cache.sha256" "$D/reproduced.sha256"
  python3 -Bm atlas.check19 "$W" graphs
  cmp "$D/streams.csv" "$T/streams.csv"
  for mode in prior all;do
   python3 -Bm atlas.ninth_score "$W" "$mode"
   echo "$mode verified"
  done
  python3 -Bm atlas.variable_census "$W" audit
  perl atlas/ninth_gate.pl --nineteenth "$D" prior all > "$D/nineteenth-gate.csv"
  cp "$D"/{all,prior}-{audit,summary}.csv "$T/"
  mkdir -p "$T/variable-census" "$H/confirm"
  cp "$D"/variable-census/{controls,loop-controls,cases,paths,loops}.csv "$T/variable-census/"
  perl atlas/ninth_gate.pl --nineteenth "$T" prior all |cmp "$D/nineteenth-gate.csv" -
  cp "$T"/{eligibility,prior-summary,prior-audit,all-summary,all-audit}.csv "$H/confirm/"
  (cd whole;python3 -B ninth_replay.py --nineteenth --extract "$W" --folder "$H/confirm")
  for name in graphs.csv methods.tsv.xz;do cmp "$T/$name" "$H/confirm/$name";done
  cp -n "$H/confirm/targets.tsv.gz" "$T/"
  gzip -dc "$H/confirm/targets.tsv.gz"|cmp - <(gzip -dc "$T/targets.tsv.gz")
  (cd whole;python3 -B ninth_replay.py --nineteenth)
  perl atlas/recent_stages.pl nineteenth > "$D/stages.csv"
  sha256sum --quiet -c "$T/export.sha256" "$T/seal.sha256" "$D/reproduced.sha256"
  python3 -Bm whole.evaluate19 "$W"
  python3 -Bm whole.evidence19 "$W" effects
  python3 -B whole/stages19.py > "$T/stages.csv"
  ;;
 *) exit 2;;
esac
date -u
echo "$1 verified"
