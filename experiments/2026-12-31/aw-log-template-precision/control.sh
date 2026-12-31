#!/usr/bin/env bash
# Takes AT's standard prepare.sh working directory and its pinned script directory.
set -euo pipefail
cd "$1"
at=$(realpath "$2")
export PYTHONHASHSEED=0 MPLBACKEND=Agg MPLCONFIGDIR="$PWD/mpl"
unset CPG_RCA_PRINT_CONCAT CPG_RCA_RETURN_LOGS CPG_RCA_TYPED_LOGS JAVA_TOOL_OPTIONS
mkdir at
cp -a base at/both
(cd at/both && git apply "$at/visibility.patch" && git apply "$at/concat.patch")
java -cp classes "$at/LogProbe.java" 2>at/commons.stderr
for mode in base on; do
    code=base
    if [[ $mode == on ]]; then
        code=at/both
        export CPG_RCA_PRINT_CONCAT=1 CPG_RCA_RETURN_LOGS=1
    fi
    (cd "$code" && python -B -m pytest -q -p no:cacheprovider tests) > "at/$mode.tests" 2>&1
    tail -1 "at/$mode.tests"
    python -B ad/timed.py "at/$mode.cost" python -B "$code/builder.py" --services-dir services --service cli --output-dir "at/$mode" > "at/$mode.log" 2>&1 &
    pids+=("$!")
done
for pid in "${pids[@]}"; do wait "$pid"; done
python -B "$at/runtime.py" "$PWD" base on > at/reference.json
python -B - "$at" <<'PY'
import json, sys
from pathlib import Path
ref = json.loads((Path(sys.argv[1]) / 'results/metrics.json').read_text())
got = json.loads(Path("at/reference.json").read_text())
for mode in got:
    assert got[mode] == ref["runtime"][mode], (mode, got[mode])
print("AT control reproduced")
PY
