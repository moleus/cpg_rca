#!/usr/bin/env bash
# Use a fresh, absolute scratch directory outside this repository.
set -euo pipefail
inputs="$(realpath "$1")"
work="$(realpath -m "$2")"
cd "$(dirname "$0")"
export PYTHONHASHSEED=0
python -B prepare.py "$inputs" "$work"
python -B hybrid.py "$work"
(
  cd "$work"
  ln -s services/cli dot
  python -B ad/timed.py ingest.json python -B ad/ingest.py base
) &
ingest=$!
python -B cli.py "$work" base-1 ac-1 hybrid-1 &
first=$!
java_files="$PWD"
(cd "$work" && java --add-modules jdk.jdi "$java_files/Observe.java" "$java_files/Exercise.java" > trace.tsv)
bash controls.sh "$work"
wait "$ingest"
bash check.sh "$work" &
audit=$!
wait "$first"
python -B stages.py "$work" &
stages=$!
python -B cli.py "$work" hybrid-2 base-2 ac-2
wait "$audit"
python -B visibility.py "$work"
python -B prepare.py "$inputs" "$work/rebuild"
python -B hybrid.py "$work/rebuild"
wait "$stages"
python -B report.py "$work" "$work/rebuild"
python -B verify.py "$work"
