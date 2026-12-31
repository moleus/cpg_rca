#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
at=$(realpath "$2")
cd "$1"
export PYTHONHASHSEED=0 MPLBACKEND=Agg MPLCONFIGDIR="$PWD/mpl"
export CPG_RCA_PRINT_CONCAT=1 CPG_RCA_RETURN_LOGS=1
(cd base && git apply --check "$here/typed.patch")
cp -a base patched
(cd patched && git apply "$at/visibility.patch" && git apply "$at/concat.patch" && git apply "$here/typed.patch")
mkdir -p aw
for mode in off typed; do
    export CPG_RCA_TYPED_LOGS=0
    if [[ $mode == typed ]]; then
        export CPG_RCA_TYPED_LOGS=1
        python -B "$here/check_rules.py" patched
    fi
    (cd patched && python -B -m pytest -q -p no:cacheprovider tests) > "aw/$mode.tests" 2>&1
    tail -1 "aw/$mode.tests"
    python -B ad/timed.py "aw/$mode.cost" python -B patched/builder.py --services-dir services --service cli --output-dir "aw/$mode" > "aw/$mode.log" 2>&1 &
    pids+=("$!")
done
for pid in "${pids[@]}"; do wait "$pid"; done
