#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
at=$(realpath "$2")
cd "$1"
export PYTHONHASHSEED=0 MPLBACKEND=Agg MPLCONFIGDIR="$PWD/mpl"
unset CPG_RCA_PRINT_CONCAT CPG_RCA_RETURN_LOGS CPG_RCA_TYPED_LOGS
for group in cli dev hold; do
    for mode in base on off typed; do
        python -B "$here/score.py" "$PWD" "$at" "$group" "$mode"
    done
done
python -B "$here/collect.py" "$PWD" "$at"
python -B "$here/verify.py" "$PWD/results"
