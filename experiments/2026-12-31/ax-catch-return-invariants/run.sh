#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
cd "$1"
export PYTHONHASHSEED=0
java -m jdk.compiler/com.sun.tools.javac.Main -proc:none -g -cp classes -d classes fixture/Cases.java "$here"/{Driver,CommonsProbe,Trace}.java
for n in '' 2; do
  java -cp classes Driver > "jvm$n.txt"
  java -cp classes Trace > "jdi$n.txt"
  java -cp classes CommonsProbe > "commons$n.txt" 2> "commons$n.err"
done
for key in jvm jdi commons; do cmp "$key.txt" "${key}2.txt"; done
cmp commons.err commons2.err
for kind in base off typed on; do
  dir=patched
  x=0
  case $kind in base) dir=base;; typed) x=typed;;on) x=1;;esac
  (cd "$dir"; CPG_RCA_EXCEPTION_EDGES="$x" python -B -m pytest -q -p no:cacheprovider) | tee "$kind-tests.txt"
done
for kind in base on typed off; do python -B "$here/build.py" "$kind" cases 1; done
if [[ "${2:-}" == --reexport ]]; then
  python -B "$here/observe.py"
  exit 0
fi
for kind in off typed on base; do python -B "$here/build.py" "$kind" cases 2; done
python -B "$here/observe.py"
python -B "$here/micro.py"
for trial in 1 2; do
  pids=()
  for kind in base off on; do
    python -B "$here/build.py" "$kind" cli "$trial" > "$kind-cli-$trial.log" 2>&1 &
    pids+=("$!")
  done
  for pid in "${pids[@]}"; do wait "$pid"; done
done
mv micro.json first-micro.json
python -B "$here/micro.py"
python -B "$here/check.py"
python -B "$here/verify.py" results
