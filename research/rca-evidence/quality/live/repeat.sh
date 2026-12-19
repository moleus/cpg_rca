#!/usr/bin/env bash
# Run after run.sh using its pinned binary. Separate clocks for four workloads.
set -euo pipefail
code="$(cd "$(dirname "$0")" && pwd)"
root="${RCA_QUALITY:-/tmp/quality}/local"
cd "$root"
unset ENABLE_SINGLE_SHARED_SESSION
for j in 2 3 4 5
do
  mkdir -p "run$j"
  pids=()
  for spec in 1-steady 6-steady 12-steady 12-burst
  do
    ./run "${spec%-*}" "${spec#*-}" >"run$j/$spec.jsonl" &
    pids+=("$!")
  done
  for pid in "${pids[@]}"; do wait "$pid"; done
done
python "$code/repeat.py" --run
