#!/usr/bin/env bash
set -eu
export PYTHONHASHSEED=0
for v in base ac hybrid; do
  python -B audit.py "$1" "$v" &
  jobs_list="${jobs_list:-} $!"
done
for child in $jobs_list; do wait "$child"; done
