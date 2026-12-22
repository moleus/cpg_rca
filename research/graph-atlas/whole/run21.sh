#!/bin/bash
# Run in the disposable reader only. The commit gates use the publisher R.
set -euo pipefail
test "$PWD" = "$ST" && test "$ST" != "$R" || exit 1
test "$ATLAS_INTAKE" = twentyfirst && test "$T" = whole/results/twentyfirst || exit 1
test "$D" = "$W/prospective-twentyfirst"
(cd "$R";sha256sum --quiet -c results/{nineteenth,twentieth,twentyfirst}-lock.sha256)
sha256sum --quiet -c "$T/reader.sha256";sha256sum --quiet -c "$T/export.sha256"
for f in whole/{blind21,test_blind21,register21,checkpoint21,modules21}.py whole/{gate21,run21}.sh;do cmp "$R/$f" "$f";done
inputs=("$T"/{graphs.csv,streams.csv,root-counts.csv,source-content.csv,file-graph.csv,quality.csv,checkpoint_full.csv,modules.csv,reader.sha256,export.sha256})
sealed=("$T"/{body.csv,receipts.csv,seal.sha256})
verify_checkpoint(){
 local revision="$1"
 test "$(git -C "$R" rev-parse "$revision^{commit}")" = "$revision"
 git -C "$R" merge-base --is-ancestor "$revision" HEAD
 git -C "$R" merge-base --is-ancestor "$revision" FETCH_HEAD
 shift
 for item in "$@" whole/{blind21,register21}.py whole/run21.sh;do
  git -C "$R" show "$revision:research/graph-atlas/$item" |cmp - "$item"
 done
}
case "$1" in
 seal)
  verify_checkpoint "$2" "${inputs[@]}"
  test ! -e "$T/targets.tsv.gz"
  python3 -Bm atlas.prepare21 "$W" prepare
  python3 -Bm atlas.prepare21 "$W" prepare
  if ! test -f "$BODY_CACHE/twentyfirst/source.csv";then python3 -Bm atlas.body21 "$W";fi
  cp -n "$BODY_CACHE/twentyfirst/source.csv" "$T/body.csv"
  cmp "$BODY_CACHE/twentyfirst/source.csv" "$T/body.csv"
  python3 -Bm whole.blind21 "$W" seal
  test "$(wc -l < "$T/receipts.csv")" = 1247
  sha256sum "$T"/{body,receipts}.csv >"$T/seal.sha256"
  sha256sum "$BODY_CACHE/twentyfirst-observed.gz" "$BODY_CACHE/twentyfirst/"{*.npz,source.csv} >"$D/cache.sha256"
  sha256sum --quiet -c "$T"/{export,seal}.sha256 "$D/cache.sha256"
  ;;
 repeat)
  verify_checkpoint "$2" "${inputs[@]}" "${sealed[@]}"
  sha256sum --quiet -c "$T/seal.sha256" "$D/cache.sha256"
  python3 -Bm whole.blind21 "$W" repeat
  sha256sum "$D/reproduced/"*.npz > "$D/reproduced.sha256"
  test "$(wc -l < "$D/reproduced.sha256")" = 178
  sha256sum --quiet -c "$T"/{export,seal}.sha256 "$D"/{cache,reproduced}.sha256
  echo "$2" >"$D/replay.commit"
  ;;
 audit)
  test "$(cat "$D/replay.commit")" = "$2"
  verify_checkpoint "$2" "${inputs[@]}" "${sealed[@]}"
  sha256sum --quiet -c "$T/seal.sha256" "$D"/{cache,reproduced}.sha256
  python3 -Bm atlas.check21 "$W" graphs
  cmp "$D/streams.csv" "$T/streams.csv"
  python3 -Bm atlas.check21 "$W" eligibility
  python3 -Bm atlas.boundaries21 "$W" twentyfirst
  for mode in prior all;do python3 -Bm atlas.ninth_score "$W" "$mode";done
  perl atlas/ninth_gate.pl --twentyfirst "$D" prior all > "$D/twentyfirst-gate.csv"
  python3 -Bm atlas.variable_census "$W" audit
  for n in eligibility masks families prior-audit all-audit twentyfirst-gate;do cp "$D/$n.csv" "$T/";done
  mkdir -p "$RUN/confirm"
  cp "$D"/{eligibility,prior-summary,prior-audit,all-summary,all-audit}.csv "$RUN/confirm/"
  (cd whole;python3 -B ninth_replay.py --twentyfirst --extract "$W" --folder "$RUN/confirm")
  for name in graphs.csv methods.tsv.xz;do cmp "$T/$name" "$RUN/confirm/$name";done
  sha256sum --quiet -c "$T"/{export,seal}.sha256 "$D/reproduced.sha256"
  ;;
 *) exit 2;;
esac
date -u
echo "$1 verified"
