#!/usr/bin/env bash
# Usage: bash run.sh /absolute/path/to/inputs /new/scratch/directory
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
repo=$(git -C "$here" rev-parse --show-toplevel)
inputs=$(realpath "$1")
mkdir "$2"
scratch=$(realpath "$2")
lab="$scratch/lab"
at="$scratch/at-tree/experiments/2026-12-31/at-log-visibility"
export PYTHONHASHSEED=0 MPLBACKEND=Agg MPLCONFIGDIR="$lab/mpl"
unset CPG_RCA_PRINT_CONCAT CPG_RCA_RETURN_LOGS CPG_RCA_TYPED_LOGS JAVA_TOOL_OPTIONS
cd "$here"
sha256sum -c FROZEN
git -C "$repo" worktree add --no-checkout --detach "$scratch/at-tree" af0567478e20b8ab882e9cf8a4407af318e911e4
git -C "$scratch/at-tree" sparse-checkout set --cone experiments/2026-12-31/at-log-visibility
git -C "$scratch/at-tree" checkout --detach af0567478e20b8ab882e9cf8a4407af318e911e4
(cd "$at"; sha256sum -c SHA256SUMS)
bash "$at/prepare.sh" "$inputs" "$lab"
bash control.sh "$lab" "$at" &
pid=$!
bash candidate.sh "$lab" "$at"
wait "$pid"
for group in dev hold; do bash fixture.sh "$lab" "$inputs" "$group"; done
bash build_fixtures.sh "$lab"
for mode in on typed; do python -B repeat.py "$lab" "$mode"; done
bash replay.sh "$lab" "$at"
bash measure.sh "$lab" "$at"
