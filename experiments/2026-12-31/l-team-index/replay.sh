#!/usr/bin/env bash
# Run only two self-contained synthetic studies plus D's public arithmetic check.
set -euo pipefail
unset PYTHONOPTIMIZE
base=$(cd "$(dirname "$0")" && pwd)
cd "$1"
(
    cd f-harness
    sha256sum -c protocol.sha256
    python3 -m unittest -v
    python3 make_demo.py demo
    python3 rank.py demo/blind/manifest.jsonl demo/blind/source demo/rankings.jsonl
    python3 evaluate.py demo/blind/manifest.jsonl demo/blind/source demo/rankings.jsonl \
        demo/evaluation/labels.jsonl demo/evaluation/history demo/results
    cmp reference/outcomes.jsonl demo/results/outcomes.jsonl
    cmp reference/summary.json demo/results/summary.json
)
(
    cd c-edges
    python3 run.py replay
    python3 -B check.py replay build/checks
)
(cd d-null && python3 -I verify.py)
python3 "$base/verify.py" .
cmp paired.csv "$base/paired.csv"
cmp diagnostics.json "$base/diagnostics.json"
echo "Index checks passed."
