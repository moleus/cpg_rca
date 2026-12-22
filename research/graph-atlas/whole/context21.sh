#!/bin/bash
# Post-replay diagnostics in a separate directory. Do not edit the reader.
set -euo pipefail
test "$PWD" = "$ST" && test "$ST" != "$R" && test "$ATLAS_INTAKE" = twentyfirst
test "$T" = whole/results/twentyfirst && test "$D" = "$W/prospective-twentyfirst"
test "$(cat "$D/replay.commit")" = "$1"
sha256sum --quiet -c "$T/reader.sha256"
sha256sum --quiet -c "$T"/{export,seal}.sha256 "$D/reproduced.sha256"
test "$(wc -l < "$T/evaluation/edits.csv")" = 550
export OBS20="$RUN/diagnostic21/obs"
folder=$(dirname "$OBS20")
mkdir -p "$folder"
for f in line_quality20 observation20 observation_effects20;do
    cmp "whole/$f.py" "$R/whole/$f.py"
    sed -e s/twentieth/twentyfirst/g -e 's/==39/==178/g' -e 's/==111/==549/g' \
        -e 's/heap=9200,cpus=3/heap=3072,cpus=1/g' \
        -e 's/from whole.observation20 import/from observation20 import/g' \
        "whole/$f.py" > "$folder/$f.py"
done
for r in $(cut -d, -f2 results/twentyfirst-pairs.csv|tail -n +2|sort -u);do
    python3 -B "$folder/line_quality20.py" "$W" "$r" "$folder/selected"
done
python3 -B "$folder/line_quality20.py" "$W" collect
python3 -B "$folder/observation20.py" "$W" build
python3 -B "$folder/observation20.py" "$W" run "$1"
python3 -B "$folder/observation_effects20.py" "$W" "$1"
sha256sum --quiet -c "$T/reader.sha256"
sha256sum --quiet -c "$T"/{export,seal}.sha256 "$D/reproduced.sha256"
