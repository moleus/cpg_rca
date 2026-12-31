"""Measure the unmodified public CLI in a fresh process, including DOT import."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def build(mode, service, trial):
    output = Path(f"{mode}-{service}-{trial}")
    output.mkdir()
    source = "base" if mode == "base" else "patched"
    argv = [sys.executable, "-B", f"{source}/builder.py", "--services-dir", "services",
            "--service", service, "--flow-max-depth", "5", "--output-dir", str(output)]
    env = dict(os.environ, PYTHONHASHSEED="0", CPG_RCA_EXCEPTION_EDGES={"typed": "typed", "on": "1"}.get(mode, "0"))
    start = time.monotonic_ns()
    pid = os.posix_spawn(argv[0], argv, env)
    _, status, usage = os.wait4(pid, 0)
    seconds = (time.monotonic_ns() - start) / 1e9
    assert status == 0
    summary = json.loads((output / service / "summary.json").read_text())
    assert summary["entrypoints_ok"] and summary["entrypoints_error"] == 0
    hashes = {p.name: digest(p) for p in sorted((output / service).glob("*.json"))}
    stats = dict(mode=mode, service=service, trial=int(trial), seconds=round(seconds, 4),
                 rss_KiB=usage.ru_maxrss, files=len(hashes), output_sha256=hashlib.sha256(
                     json.dumps(hashes, sort_keys=True).encode()).hexdigest())
    (output / "cost.json").write_text(json.dumps(stats))
    print(stats)


if __name__ == "__main__":
    mode, service, trial = sys.argv[1:]
    assert mode in ("base", "off", "typed", "on")
    build(mode, service, trial)
