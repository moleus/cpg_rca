"""Measure a fresh Drain control process, including output serialization."""

import argparse
import json
from pathlib import Path
import resource
import subprocess
import sys
import time


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resources", type=Path, required=True)
    args, child_args = parser.parse_known_args(argv)
    command = [sys.executable, "-m", "eval.ranking.run_drain_baseline", *child_args]
    started = time.perf_counter()
    process = subprocess.run(command)
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    report = {
        "command": command, "exit_code": process.returncode,
        "wall_seconds": time.perf_counter() - started,
        "user_cpu_seconds": usage.ru_utime, "system_cpu_seconds": usage.ru_stime,
        "peak_rss_bytes": usage.ru_maxrss * 1024,
        "scope": "Fresh child process including imports, all windows, and JSON output serialization. Linux ru_maxrss KiB multiplied by1024.",
    }
    args.resources.parent.mkdir(parents=True, exist_ok=True)
    args.resources.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))
    return process.returncode


if __name__ == "__main__":
    raise SystemExit(main())
