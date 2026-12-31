#!/usr/bin/env bash
# Run from the private workspace. Separate workers per service, never split a pair.
set -euo pipefail
E=$(cd "$(dirname "$0")" && pwd)
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
unset PYTHONPATH PYTHONOPTIMIZE
run() {
    taskset -c "$cpu" py/bin/python "$E/measure.py" "$service" "$1" "$2"
    # Keep a fresh child for each row, even the last command of a shell.
    echo "completed $service $1 $2"
}
plain() (
    local service=$1 cpu=$2
    run original control
    for i in 1 2 3 4 5 6; do
        if ((i % 2)); then run fast p$i; run local p$i
        else run local p$i; run fast p$i; fi
    done
)
profiles() (
    local service=$1 cpu=$2
    cd diag
    run fast prof1
    run off prof1
    run local prof1
    run local_off prof1
    run local prof2
    run fast prof2
    run fast prof3
    run local prof3
)
plain dot 1 & a=$!
plain scale 3 & b=$!
profiles dot 0 & c=$!
profiles scale 2 & d=$!
status=0
for job in "$a" "$b" "$c" "$d"; do wait "$job" || status=1; done
test "$status" = 0
py/bin/python "$E/report.py"
