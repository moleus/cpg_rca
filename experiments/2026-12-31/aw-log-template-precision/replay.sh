#!/usr/bin/env bash
# AT's unmodified script expects its code under base/ and artifacts under at/<mode>.
set -euo pipefail
at=$(realpath "$2")
cd "$1"
mkdir -p replay/at
ln -s ../../at/base replay/at/base
ln -s ../../aw/typed replay/at/typed
ln -s ../../at/commons.stderr replay/at/commons.stderr
ln -s ../patched replay/base
export PYTHONHASHSEED=0 MPLBACKEND=Agg MPLCONFIGDIR="$PWD/mpl"
export CPG_RCA_PRINT_CONCAT=1 CPG_RCA_RETURN_LOGS=1 CPG_RCA_TYPED_LOGS=1
python -B "$at/runtime.py" "$PWD/replay" typed > replay/result.json
