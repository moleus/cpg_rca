#!/bin/sh
# Run from this directory. No dependency installation, training, or downloads beyond Git objects.
set -eu
python3 -B - <<'PY'
import platform
import sqlite3
import numpy
print(platform.system(), platform.machine(), platform.python_implementation(),
      platform.python_version(), "NumPy", numpy.__version__, "SQLite", sqlite3.sqlite_version)
PY
git --version
for seed in 0 1 20261231
do
    echo "PYTHONHASHSEED=$seed"
    PYTHONHASHSEED=$seed python3 -B policy.py --check
done
python3 -B -m unittest -v test_policy
sha256sum -c SHA256SUMS
