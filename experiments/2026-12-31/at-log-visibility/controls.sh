#!/usr/bin/env bash
set -eu
cd "$1"
export PYTHONHASHSEED=0 MPLBACKEND=Agg MPLCONFIGDIR="$PWD/mpl"
for mode in base off flow on; do
    export CPG_RCA_RETURN_LOGS=0 CPG_RCA_PRINT_CONCAT=0
    case "$mode" in
        base) code=base ;;
        off) code=at/both ;;
        flow) code=at/patch; export CPG_RCA_RETURN_LOGS=1 ;;
        on) code=at/both; export CPG_RCA_RETURN_LOGS=1 CPG_RCA_PRINT_CONCAT=1 ;;
    esac
    (cd "$code" && python -B -m pytest -q -p no:cacheprovider tests) > "at/$mode.tests" 2>&1
    tail -1 "at/$mode.tests"
    python -B "$code/builder.py" --services-dir at/mre --service probe --output-dir "at/mre-$mode" >"at/mre-$mode.log" 2>&1
done
python -B at/both/builder.py --services-dir at/mre --service probe --output-dir at/zero --flow-max-depth 0 > at/zero.log 2>&1
