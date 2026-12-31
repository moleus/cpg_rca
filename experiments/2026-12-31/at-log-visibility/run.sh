#!/usr/bin/env bash
# Start with an AK scratch directory or a new directory made by prepare.sh.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
cd "$1"
work="$PWD"
export PYTHONHASHSEED=0 MPLBACKEND=Agg MPLCONFIGDIR="$work/mpl"
unset CPG_RCA_RETURN_LOGS CPG_RCA_PRINT_CONCAT
mkdir at
cp -a base at/patch
(cd at/patch && git apply --check "$here/visibility.patch" && git apply "$here/visibility.patch")
cp -a at/patch at/both
(cd at/both && git apply --check "$here/concat.patch" && git apply "$here/concat.patch")
bash "$here/fixture.sh" "$work"
bash "$here/controls.sh" "$work"

build_release() {
    local mode="$1" code="$2"
    python -B ad/timed.py "at/$mode.cost" python -B "$code/builder.py" --services-dir services --service cli --output-dir "at/$mode" > "at/build-$mode.log" 2>&1
}
build_release base base &
pid_base=$!
build_release off at/both &
pid_off=$!
CPG_RCA_RETURN_LOGS=1 build_release flow at/patch &
pid_flow=$!
CPG_RCA_RETURN_LOGS=1 CPG_RCA_PRINT_CONCAT=1 build_release on at/both &
pid_on=$!
for pid in "$pid_base" "$pid_off" "$pid_flow" "$pid_on"; do wait "$pid"; done

for mode in base flow on; do
    python -B "$here/repeat.py" "$work" "$mode"
done
python -B "$here/mechanism.py" "$work" base > at/trace-base.json
CPG_RCA_RETURN_LOGS=1 python -B "$here/mechanism.py" "$work" flow > at/trace-flow.json
CPG_RCA_RETURN_LOGS=1 CPG_RCA_PRINT_CONCAT=1 python -B "$here/mechanism.py" "$work" on > at/trace-on.json
python -B "$here/runtime.py" "$work" base off flow on > at/runtime.json
python -B "$here/report.py" "$work"
python -B "$here/verify.py" at
