"""One Linux command per process. Report wall time and ru_maxrss for its child."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path


def run(output, argv):
    start = time.perf_counter()
    with subprocess.Popen(argv) as child:
        _, status, usage = os.wait4(child.pid, 0)
        child.returncode = os.waitstatus_to_exitcode(status)
    result = {
        "elapsed_seconds": round(time.perf_counter() - start, 3),
        "max_rss_KiB": usage.ru_maxrss,
        "exit": child.returncode,
    }
    Path(output).write_text(json.dumps(result, indent=2) + "\n")
    print(output, result, flush=True, file=sys.stderr)
    return child.returncode


if __name__ == "__main__":
    sys.exit(run(sys.argv[1], sys.argv[2:]))
