#!/bin/bash
# Run in the disposable reader only. The commit gates use the publisher R.
set -euo pipefail
test "$PWD" = "$ST" && test "$ST" != "$R" || exit 1
test "$ATLAS_INTAKE" = twentysecond && test "$T" = whole/results/twentysecond || exit 1
test "$D" = "$W/prospective-twentysecond"
(cd "$R";sha256sum --quiet -c results/{nineteenth,twentieth,twentyfirst,twentysecond}-lock.sha256)
sha256sum --quiet -c "$T/reader.sha256";sha256sum --quiet -c "$T/export.sha256"
adapters=(whole/{blind22,test_blind22,register22,checkpoint22,source22,stage22,scope22,quality22,order22,evaluate22,build22}.py whole/{gate22,run22,after22}.sh)
for f in "${adapters[@]}";do cmp "$R/$f" "$f";done
inputs=("$T"/{graphs.csv,streams.csv,root-counts.csv,source-content.csv,file-graph.csv,quality.csv,checkpoint_full.csv,classes.sha256,reader.sha256,export.sha256})
sealed=("$T"/{body.csv,receipts.csv,seal.sha256})
verify_checkpoint(){
 local revision="$1"
 test "$(git -C "$R" rev-parse "$revision^{commit}")" = "$revision"
 git -C "$R" merge-base --is-ancestor "$revision" HEAD
 git -C "$R" merge-base --is-ancestor "$revision" FETCH_HEAD
 shift
 for item in "$@" "${adapters[@]}";do
  git -C "$R" show "$revision:research/graph-atlas/$item" |cmp - "$item"
 done
}
case "$1" in
 seal)
  verify_checkpoint "$2" "${inputs[@]}"
  test ! -e "$T/targets.tsv.gz"
  test ! -e "$T/receipts.csv" && test ! -e "$T/seal.sha256" || exit 1
  python3 -Bm atlas.prepare22 "$W" prepare
  python3 -Bm atlas.prepare22 "$W" prepare
  if ! test -f "$BODY_CACHE/twentysecond/source.csv";then python3 -Bm atlas.body22 "$W";fi
  cp -n "$BODY_CACHE/twentysecond/source.csv" "$T/body.csv"
  cmp "$BODY_CACHE/twentysecond/source.csv" "$T/body.csv"
  python3 -Bm whole.blind22 "$W" seal
  test "$(wc -l < "$T/receipts.csv")" = 71
  python3 -Bm whole.order22 receipts
  sha256sum "$T"/{body,receipts}.csv >"$T/seal.sha256"
  sha256sum "$BODY_CACHE/twentysecond-observed.gz" "$BODY_CACHE/twentysecond/"{*.npz,source.csv} >"$D/cache.sha256"
  sha256sum --quiet -c "$T"/{export,seal}.sha256 "$D/cache.sha256"
  ;;
 repeat)
  verify_checkpoint "$2" "${inputs[@]}" "${sealed[@]}"
  sha256sum --quiet -c "$T/seal.sha256" "$D/cache.sha256"
  python3 -Bm whole.blind22 "$W" repeat
  python3 -Bm whole.order22 verify "$D"
  sha256sum "$D/reproduced/"*.npz > "$D/reproduced.sha256"
  test "$(wc -l < "$D/reproduced.sha256")" = 10
  sha256sum --quiet -c "$T"/{export,seal}.sha256 "$D"/{cache,reproduced}.sha256
  echo "$2" >"$D/replay.commit"
  ;;
 audit)
  test "$(cat "$D/replay.commit")" = "$2"
  verify_checkpoint "$2" "${inputs[@]}" "${sealed[@]}"
  sha256sum --quiet -c "$T/seal.sha256" "$D"/{cache,reproduced}.sha256
  python3 -Bm atlas.check22 "$W" graphs
  cmp "$D/streams.csv" "$T/streams.csv"
  python3 -Bm atlas.check22 "$W" eligibility
  python3 -Bm atlas.boundaries22 "$W" twentysecond
  for mode in prior all;do python3 -Bm atlas.ninth_score "$W" "$mode";done
  perl atlas/ninth_gate.pl --twentysecond "$D" prior all > "$D/twentysecond-gate.csv"
  python3 -Bm atlas.variable_census "$W" audit
  for n in eligibility masks families prior-audit all-audit twentysecond-gate;do cp "$D/$n.csv" "$T/";done
  mkdir -p "$RUN/confirm"
  cp "$D"/{eligibility,prior-summary,prior-audit,all-summary,all-audit}.csv "$RUN/confirm/"
  (cd whole;python3 -B ninth_replay.py --twentysecond --extract "$W" --folder "$RUN/confirm")
  for name in graphs.csv methods.tsv.xz;do cmp "$T/$name" "$RUN/confirm/$name";done
  sha256sum --quiet -c "$T"/{export,seal}.sha256 "$D/reproduced.sha256"
  ;;
 *) exit 2;;
esac
date -u
echo "$1 verified"
