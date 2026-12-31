"""Measure two complete offline runs in fresh interpreters."""
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

from inputs import HOME, check, digest


def run(cache):
    runs = []
    previous = None
    for seed in ('17', '83'):
        start = time.monotonic()
        result = subprocess.check_output([sys.executable, '-B', HOME/'run.py', cache],
                                         env={**os.environ, 'PYTHONHASHSEED': seed})
        elapsed = time.monotonic() - start
        check(not previous or previous == result, 'repeat mismatch')
        runs.append(dict(hashseed=int(seed), seconds=round(elapsed, 3), sha256=digest(result)))
        previous = result
    return dict(runs=runs, python=platform.python_version(), machine=platform.machine(),
                system=platform.system(), results=json.loads(previous))


if __name__ == '__main__':
    print(json.dumps(run(Path(sys.argv[1]).resolve()), indent=2, sort_keys=True))
