#!/bin/sh
# Use a fresh external directory. All third-party inputs remain local there.
set -eu
: "${WORK:?Set WORK to a new absolute directory outside the experiment}"
: "${SCALA_CLI_JAR:?Set SCALA_CLI_JAR to the Scala CLI 1.20.0 bootstrapped jar}"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1
python3 -m unittest -q test_u
python3 smoke.py
python3 cohort.py
python3 corroborate.py
sh extract.sh
python3 predict.py "$WORK/blind" "$WORK/graphs" "$WORK/frozen"
python3 fork_graph.py "$WORK/blind" "$WORK/upstream" "$WORK/fork.json"
python3 repeat.py
python3 predict.py "$WORK/blind" "$WORK/graphs" "$WORK/second"
cmp "$WORK/frozen/manifest.json" "$WORK/second/manifest.json"
seal=$(sha256sum "$WORK/frozen/manifest.json" | cut -d' ' -f1)
fork_seal=$(sha256sum "$WORK/fork.json" | cut -d' ' -f1)
python3 -c 'import json,sys; s=json.load(open("seals.json")); assert sys.argv[1:] == [s["manifest_sha256"], s["fork_sha256"]]' "$seal" "$fork_seal"
python3 score.py "$seal" "$fork_seal" "$WORK/metrics.json"
cmp metrics.json "$WORK/metrics.json"
cmp repeat.json "$WORK/repeat.json"
python3 opportunity.py "$WORK/opportunity.json"
cmp opportunity.json "$WORK/opportunity.json"
