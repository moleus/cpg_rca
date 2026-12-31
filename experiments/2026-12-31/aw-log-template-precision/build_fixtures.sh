#!/usr/bin/env bash
# Use exactly the same DOT path in every mode, including both repeated runs.
set -euo pipefail
cd "$1"
export PYTHONHASHSEED=0 MPLBACKEND=Agg MPLCONFIGDIR="$PWD/mpl"
for group in dev hold; do
    mkdir "$group/build"
    for mode in base on off typed on2 typed2; do
        export CPG_RCA_PRINT_CONCAT=1 CPG_RCA_RETURN_LOGS=1 CPG_RCA_TYPED_LOGS=0
        code=patched
        case "$mode" in
            base) code=base; export CPG_RCA_PRINT_CONCAT=0 CPG_RCA_RETURN_LOGS=0 ;;
            on*) code=at/both ;;
            typed*) export CPG_RCA_TYPED_LOGS=1 ;;
        esac
        out="$group/build/$mode"
        python -B ad/timed.py "$out.cost" python -B "$code/builder.py" --services-dir "$group/services" --service fixture --output-dir "$out" >"$out.log" 2>&1
    done
    for mode in on typed; do
        diff -rq "$group/build/$mode/fixture" "$group/build/${mode}2/fixture"
    done
done
