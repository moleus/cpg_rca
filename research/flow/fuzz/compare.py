#!/usr/bin/env python3
"""Several versions of the graph on the same random programs.

compare.py NAME=CHECKOUT ... [seconds=100] [from=SEED] [kept=FILE.gz]

CHECKOUT: a folder with research/flow and research/scale of one version (git archive REF research/flow research/scale | tar -x -C FOLDER), or one that trial.py made.
Without kept= new programs are generated and run for so many seconds, their answers go to random.gz; with it the saved answers are judged again, without Java.
The exit code is 1 when the last version loses a dependence."""

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from scipy.stats import chi2

HERE = Path(__file__).resolve().parent


def flow_of(checkout):
    return next(p for p in (Path(checkout) / "research/flow", Path(checkout) / "flow") if (p / "flowgraph.py").exists())


def main():
    opts = dict(a.split("=", 1) for a in sys.argv[1:])
    seconds, first, kept = opts.pop("seconds", "100"), int(opts.pop("from", int(time.time()) % 10 ** 6 * 1000 + 10 ** 9)), opts.pop("kept", None)
    graphs = {name: str(flow_of(x)) for name, x in opts.items()}
    if not kept:
        kept = "random.gz"
        print("seeds from", first)
        subprocess.run([sys.executable, str(HERE / "fuzz.py"), "run", str(first), str(first + 10 ** 6), "seconds=" + seconds, "off=G1", "keep=" + kept, "out=" + os.devnull],
                       env={**os.environ, "FUZZ_FLOW": list(graphs.values())[-1]}, check=True, stderr=subprocess.DEVNULL)
    rows = {}
    with tempfile.TemporaryDirectory() as tmp:
        for name, flow in graphs.items():
            subprocess.run([sys.executable, str(HERE / "fuzz.py"), "replay", kept, "out=" + tmp + "/out"], env={**os.environ, "FUZZ_FLOW": flow}, check=True)
            rows[name] = {r["seed"]: r for r in map(json.loads, open(tmp + "/out"))}
            print("%-12s crashes on %d of %d programs" % (name, sum("crash" in r for r in rows[name].values()), len(rows[name])))
    common = set.intersection(*[{s for s, r in x.items() if "crash" not in r} for x in rows.values()])
    print("programs: %d. A dependence is a method whose changed value changes the log line" % len(common))
    for name, x in rows.items():
        all_, lost = sum(x[s]["kinds"].get(k, 0) for s in common for k in ("value", "throw")), sum(len(x[s]["lost"]) for s in common)
        print("%-12s lost %d of %d = %.2f per 1000, 95 %% bound %.2f; programs with a loss %d; programs where pruning removes a method that ran %d; methods in a slice %.1f, kept by pruning %.1f" % (
            name, lost, all_, 1000 * lost / max(all_, 1), 1000 * chi2.ppf(0.95, 2 * lost + 2) / 2 / max(all_, 1), sum(bool(x[s]["lost"]) for s in common), sum(bool(x[s]["dead"]) for s in common),
            sum(len(x[s]["slice"]) for s in common) / max(len(common), 1), sum(len(x[s]["possible"]) for s in common) / max(len(common), 1)))
    last = list(rows.values())[-1]
    print("lost by the last version:", [(s, last[s]["lost"]) for s in sorted(common) if last[s]["lost"]][:20])
    print("removed by the last version:", [(s, last[s]["dead"]) for s in sorted(common) if last[s]["dead"]][:20])
    sys.exit(any(last[s]["lost"] for s in common))


if __name__ == "__main__":
    main()
