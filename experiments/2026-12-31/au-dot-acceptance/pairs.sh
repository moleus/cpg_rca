#!/usr/bin/env bash
# Run in the directory created by prepare.sh with P pointing to the pinned Python.
set -euo pipefail
E=$(cd -- "$(dirname "$0")" && pwd)
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
cpu=${CPU:-1}
pair() {
    local name=$1 file=$2 n=$3 v
    shift 3
    for v in "$@"; do
        date -u +%T
        taskset -c "$cpu" "$P" "$E/measure.py" "$v" "$file" "runs/$name-$n-$v.json" > "runs/$name-$n-$v.log" 2>&1
        tail -1 "runs/$name-$n-$v.log"
    done
}
case "$1" in
    real)
        mkdir runs reference
        pair real dot/export.dot 1 base guard
        pair real dot/export.dot 2 guard base
        pair real dot/export.dot 3 base guard
        ;;
    small)
        for k in 1 2 4 8 16 32 64 128 late; do
            pair "$k" "samples/$k/export.dot" 1 guard base
            pair "$k" "samples/$k/export.dot" 2 base guard
            pair "$k" "samples/$k/export.dot" 3 guard base
            pair "$k" "samples/$k/export.dot" 4 base guard
        done
        ;;
    *) exit 2 ;;
esac
