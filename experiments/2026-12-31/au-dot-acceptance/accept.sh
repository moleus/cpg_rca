#!/usr/bin/env bash
# Run after pairs.sh real. No timing samples overlap with the stress tests.
set -euo pipefail
E=$(cd -- "$(dirname "$0")" && pwd)
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
cpu=${CPU:-1}
case "$1" in
    cli)
        "$P" "$E/fixtures.py"
        taskset -c "$cpu" "$P" "$E/cli.py" dot picnic late
        ;;
    checks)
        for v in base guard; do
            "$P" "$E/checks.py" "$v"
            "$P" "$E/checks.py" "$v" "${ALT:-/usr/lib/python3/dist-packages}"
        done
        "$P" "$E/checks.py" summary > checks.json
        "$P" "$E/checks.py" sharing > sharing.json
        ;;
    parallel)
        for v in base guard; do
            for kind in thread locked process repeat warm; do
                "$P" "$E/readers.py" "$v" "$kind"
            done
        done
        ;;
    *) exit 2 ;;
esac
