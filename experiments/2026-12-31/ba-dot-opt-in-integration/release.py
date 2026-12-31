"""One fresh builder process per row. Run from the private study directory."""
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time

import networkx
import pydot
import pyparsing


def sha(data):
    return hashlib.sha256(data).hexdigest()


def files(root):
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in sorted(root.rglob("*")) if p.is_file()}


def digest(tree):
    return sha(json.dumps({k: sha(v) for k, v in tree.items()}, sort_keys=True).encode())


def run(label):
    assert os.environ["PYTHONHASHSEED"] == "0"
    versions = [networkx.__version__, pydot.__version__, pyparsing.__version__]
    assert versions == ["3.6.1", "4.0.1", "3.3.2"]
    dot = Path("dot/export.dot")
    output = Path("release-output")
    assert not output.exists() and not Path(label).exists()
    source = sha(dot.read_bytes())
    variant = {"control": "base", "off": "ba", "on1": "ba", "on2": "ba"}[label]
    command = [sys.executable, variant + "/builder.py", "--services-dir", ".",
               "--service", "dot", "--output-dir", str(output)]
    fast = label.startswith("on")
    if fast:
        command.append("--fast-dot")
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.perf_counter_ns()
    proc = subprocess.run(command, capture_output=True, check=True)
    wall_ns = time.perf_counter_ns() - start
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime
    assert sha(dot.read_bytes()) == source
    assert not proc.stdout and b"[ERROR]" not in proc.stderr
    events = [line for line in proc.stderr.decode().splitlines() if "dot_parse " in line]
    assert len(events) == int(fast)
    if fast:
        assert "backend=guard reason=pinned status=ok" in events[0]
    tree = files(output)
    rows = json.loads(tree["services_index.json"])
    assert len(rows) == 1 and rows == [json.loads(tree["dot/summary.json"])]
    summary = rows[0]
    fields = ("nodes", "edges", "entrypoints_total", "entrypoints_ok",
              "entrypoints_error", "templates")
    assert [summary[k] for k in fields] == [5020, 35431, 30, 30, 0, 0]
    assert len(tree) == 64
    for suffix in (".flow.json", ".fsm.json"):
        assert sum(name.endswith(suffix) for name in tree) == 30
    if label != "control":
        assert files(Path("control")) == tree
    output.rename(label)
    print(json.dumps(dict(label=label, python=platform.python_version(), versions=versions,
                          cpus=sorted(os.sched_getaffinity(0)), dot_sha256=source,
                          dot_bytes=dot.stat().st_size, files=len(tree), tree_sha256=digest(tree),
                          wall_ns=wall_ns, cpu_s=round(cpu, 6), peak_kib=after.ru_maxrss,
                          event_count=len(events), exit_code=proc.returncode,
                          counts={k: summary[k] for k in fields}), sort_keys=True))


if __name__ == "__main__":
    run(sys.argv[1])
