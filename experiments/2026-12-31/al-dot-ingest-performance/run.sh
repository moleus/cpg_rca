#!/usr/bin/env bash
# Run in a fresh prepare.py output directory. Set P to the venv's absolute interpreter.
set -euo pipefail
E=$(cd -- "$(dirname -- "$0")" && pwd)
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
P=${P:-python3}
case "$P" in /*) ;; *) P=$(command -v "$P");; esac
AD=experiments/2026-12-31/ad-real-call-coverage
log() { printf '%s %s\n' "$(date -u +%T)" "$*"; }
batch() {
    local failed=0 p
    for p in "$@"; do wait "$p" || failed=1; done
    return "$failed"
}
real() {
    local v=$1 profile=$2 n
    local -a jobs=()
    log "Commons $v"
    for n in 1 2 3; do
        taskset -c "$((n-1))" "$P" "$E/measure.py" "$v" dot/export.dot "$n" "runs/commons-$v-$n.json" &
        jobs+=("$!")
    done
    taskset -c 3 "$P" "$E/sample_cpu.py" "$v" dot/export.dot "$profile" &
    batch "$!" "${jobs[@]}"
}
synthetic() {
    local cpu=$1 fixture trial v
    shift
    while (( $# )); do
        fixture=$1 trial=$2
        for v in "$3" "$4"; do
            log "$fixture $trial $v"
            taskset -c "$cpu" "$P" "$E/measure.py" "$v" "$fixture.dot" "$trial" "runs/$fixture-$v-$trial.json"
        done
        shift 4
    done
}
cli() {
    local v=$1 cpu=$2
    log "CLI $v"
    taskset -c "$cpu" "$P" "$v/builder.py" --services-dir . --service dot --output-dir "cli-$v" > "cli-$v.log" 2>&1
    if [[ $v == patched ]]; then
        log "AD ingest $v"
        taskset -c "$cpu" "$P" "$AD/ingest.py" "$v"
    fi
}
check_patch() {
    local trial
    mkdir -p micro
    sed -n '1,16p' dot/export.dot > micro/head.dot
    tail -n 16 dot/export.dot >> micro/head.dot
    for trial in patched base; do
        taskset -c 4 "$P" "$E/measure.py" "$trial" micro/head.dot 0 "micro/$trial.json"
    done
    "$P" "$E/fixtures.py"
    taskset -c 4 "$P" "$E/check.py" > checks.json
    taskset -c 4 "$P" "$E/count.py" > counts.json
    taskset -c 4 "$P" "$E/cli_error.py" > cli_error.json
}

if [[ ${1:-all} == all ]]; then
    mkdir runs
    cp -a base patched
    patch --fuzz=0 -p1 -d patched < "$E/comment-guard.patch"
    real base profile.json &
    baseline=$!
    check_patch
    wait "$baseline"
elif [[ $1 == after-base ]]; then
    test -s profile.json
    for n in 1 2 3; do test -s "runs/commons-base-$n.json"; done
else
    exit 2
fi
real patched profile-patched.json
synthetic 0 chain 1 base patched grid 1 patched base grid 3 base patched &
one=$!
synthetic 1 grid 2 base patched chain 2 patched base chain 3 base patched &
two=$!
cli base 2 &
three=$!
cli patched 3 &
batch "$!" "$one" "$two" "$three"
"$P" "$E/verify.py" > summary.json
cat summary.json
