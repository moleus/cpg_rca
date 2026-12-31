#!/usr/bin/env bash
# Run in a new private subdirectory. A different prediction hash stops before labels.
set -euo pipefail
cd "$(dirname "$0")"
work=$(mktemp -d ./run.XXXXXXXX)
echo "Run directory $work"
cp Index.java PROTOCOL.md acquire.py predict.py historical.py labels.py replay.py analyze.py inputs.csv test_pilot.py "$work/"
cp SEAL.json "$work/expected.json"
cd "$work"
unset PYTHONOPTIMIZE
mkdir build
python3 acquire.py
python3 historical.py
java -m jdk.compiler/com.sun.tools.javac.Main -proc:none -d build Index.java
java -cp build Index | tee build/index-time.tsv
python3 predict.py
cmp expected.json SEAL.json
python3 labels.py
python3 replay.py
python3 analyze.py
python3 -m unittest -v test_pilot
