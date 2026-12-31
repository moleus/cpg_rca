"""One fresh parent, one real CLI process, one private output tree."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def measure(service, mode, tag):
    assert __debug__ and os.environ["PYTHONHASHSEED"] == "0"
    assert os.environ["PYTHONDONTWRITEBYTECODE"] == "1"
    assert service in ("dot", "scale")
    variant = {"original": "base", "off": "ba", "fast": "ba",
               "local": "be", "local_off": "be"}[mode]
    profiled = tag.startswith("prof")
    if profiled:
        variant += "-probe"
    fast = mode in ("fast", "local")
    row = f"{service}-{tag}-{mode}"
    out = Path(f"{service}-output")
    assert not out.exists() and not Path(row).exists()
    dot = Path(service, "export.dot")
    before = sha(dot)
    cmd = [sys.executable, variant + "/builder.py", "--services-dir", ".",
           "--service", service, "--output-dir", str(out)]
    if fast:
        cmd.append("--fast-dot")
    env = os.environ.copy()
    if profiled:
        env["PROFILE_OUT"] = row + ".profile"
    assert resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss == 0
    start = time.perf_counter_ns()
    proc = subprocess.run(cmd, capture_output=True, env=env)
    end = time.perf_counter_ns()
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    Path(row + ".log").write_bytes(proc.stderr)
    assert proc.returncode == 0 and not proc.stdout and b"[ERROR]" not in proc.stderr
    assert sha(dot) == before
    assert proc.stderr.count(b"dot_parse ") == int(fast)
    if fast:
        assert b"backend=guard reason=pinned status=ok" in proc.stderr
    summaries = json.loads((out / "services_index.json").read_bytes())
    summary = json.loads((out / service / "summary.json").read_bytes())
    assert summaries == [summary] and "error" not in summary
    assert summary.get("status") != "error" and summary["entrypoints_error"] == 0
    index = json.loads((out / service / "index.json").read_bytes())
    assert len(index) == summary["entrypoints_total"] == summary["entrypoints_ok"] > 0
    assert all(r["status"] == "ok" for r in index)
    assert len(list(out.rglob("*.flow.json"))) == len(list(out.rglob("*.fsm.json"))) == len(index)
    files = sorted(p for p in out.rglob("*") if p.is_file())
    assert len(files) == 2 * len(index) + 4
    hashes = {p.relative_to(out).as_posix(): sha(p) for p in files}
    counts = {k: summary[k] for k in ("nodes", "edges", "templates", "entrypoints_ok", "entrypoints_error")}
    for k in ("reachable_methods", "semantic_nodes", "fsm_states", "fsm_transitions"):
        counts[k] = sum(r[k] for r in index)
    data = dict(service=service, mode=mode, tag=tag, cpu=sorted(os.sched_getaffinity(0)),
                dot_sha256=before, dot_bytes=dot.stat().st_size, files=len(files),
                tree_sha256=hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest(),
                bytes=sum(p.stat().st_size for p in files), counts=counts,
                wall_ns=end-start, cpu_s=usage.ru_utime+usage.ru_stime, peak_kib=usage.ru_maxrss)
    if profiled:
        data["profile"] = json.loads(Path(row + ".profile").read_text())
        profile = data["profile"]
        profile["startup_ns"] = profile.pop("ready") - start
        profile["shutdown_ns"] = end - profile.pop("done")
        assert profile["startup_ns"] + profile["shutdown_ns"] + sum(
            st["wall_ns"] for st in profile["stages"].values()) == data["wall_ns"]
    out.rename(row)
    Path(row + ".json").write_text(json.dumps(data, sort_keys=True))
    print(row, round(data["wall_ns"] / 1e9, 3), data["peak_kib"], data["files"], counts, flush=True)


if __name__ == "__main__":
    measure(*sys.argv[1:])
