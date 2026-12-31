"""Measure uninstrumented builder processes on one unchanged export."""
import json
import os
from pathlib import Path
import subprocess as sp
import sys
from concurrent.futures import ThreadPoolExecutor

WORK = Path(sys.argv[1]).resolve()
os.chdir(WORK)
os.environ.update(PYTHONHASHSEED="0", MPLBACKEND="Agg", MPLCONFIGDIR=str(WORK / "mpl"))


def run(tag):
    variant = tag.split("-")[0]
    output = Path(tag)
    output.mkdir()
    with (output / "run.log").open("w") as log:
        sp.run([sys.executable, "-B", "ad/timed.py", output/"cost.json", sys.executable,
                "-B", f"{variant}/builder.py", "--services-dir", "services", "--service", "cli",
                "--output-dir", tag, "--flow-max-depth", "5"], stdout=log, stderr=log, check=True)
    summary, = json.loads((output / "services_index.json").read_text())
    assert summary["entrypoints_ok"] == summary["entrypoints_total"] > 0
    assert summary["entrypoints_error"] == 0
    print(tag, summary, (output/"cost.json").read_text(), flush=True)


with ThreadPoolExecutor(max_workers=3) as pool:
    list(pool.map(run, sys.argv[2:]))
