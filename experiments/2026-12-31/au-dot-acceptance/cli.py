"""Actual builder.py entry point. Run on a single CPU, after pairs.sh real."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from measure import digest


def tree(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def clean(stderr):
    text = re.sub(rb"^\d\d:\d\d:\d\d ", b"", stderr, flags=re.MULTILINE)
    return re.sub(rb'File "[^"]*/(?:base|guard)/builder.py", line \d+',
                  b'File "builder.py", line N', text)


def execute(mode, folder, service):
    out = Path("cli-output")
    assert not out.exists()
    cmd = [sys.executable, "-B", f"{mode}/builder.py", "--services-dir", folder,
           "--service", service, "--output-dir", str(out)]
    start = time.perf_counter_ns()
    with Path(f"{mode}-{service}.stdout").open("wb") as stdout, \
            Path(f"{mode}-{service}.stderr").open("wb") as stderr:
        with subprocess.Popen(cmd, stdout=stdout, stderr=stderr) as proc:
            pid, status, usage = os.wait4(proc.pid, 0)
            assert pid == proc.pid
            proc.returncode = os.waitstatus_to_exitcode(status)
    wall_ns = time.perf_counter_ns() - start
    assert proc.returncode == 0
    values = tree(out)
    out.rename(f"cli-{mode}-{service}")
    return (
        dict(mode=mode, exit=proc.returncode, wall_ns=wall_ns, rss_kib=usage.ru_maxrss,
             cpu_s=usage.ru_utime + usage.ru_stime),
        values, Path(stdout.name).read_bytes(), Path(stderr.name).read_bytes()
    )


def compare(folder, service):
    path = Path(folder, service, "export.dot")
    before = digest(path)
    a, left, out_a, err_a = execute("guard", folder, service)
    print(service, a, flush=True)
    b, right, out_b, err_b = execute("base", folder, service)
    print(service, b, flush=True)
    assert before == digest(path)
    files = sorted(left.keys() | right.keys())
    different = [p for p in files if left.get(p) != right.get(p)]
    report = dict(input_sha256=before, runs=[a, b], files=len(files), differing=len(different),
                  stdout_equal=out_a == out_b, stderr_equal_clean=clean(err_a) == clean(err_b))
    for mode, data in [("guard", left), ("base", right)]:
        row, = json.loads(data["services_index.json"])
        report[mode] = {"tree_sha256": hashlib.sha256(json.dumps(
            {k: hashlib.sha256(v).hexdigest() for k, v in data.items()}, sort_keys=True
        ).encode()).hexdigest()}
        if service == "late":
            assert row["status"] == "error" and row["error"].startswith("ValueError:")
            assert len(data) == 1
            report[mode]["error"] = "ValueError"
        else:
            assert row["entrypoints_error"] == 0 and row["entrypoints_ok"] > 0
            assert row["entrypoints_total"] == row["entrypoints_ok"]
            assert row == json.loads(data[service + "/summary.json"])
            entries = json.loads(data[service + "/index.json"])
            assert len(entries) == row["entrypoints_total"] and all(e["status"] == "ok" for e in entries)
            assert len(data) == 4 + 2 * len(entries)
            assert all(service + "/" + e[key] in data for e in entries for key in ["flow_file", "fsm_file"])
            assert json.loads(data[service + "/trie.json"])["templates_total"] == row["templates"]
            if service == "picnic":
                assert row["templates"] > 0
            report[mode].update({k: v for k, v in row.items() if isinstance(v, int)})
            report[mode]["fsm_states"] = sum(e["fsm_states"] for e in entries)
            if service == "picnic":
                report[mode]["fsm_transitions"] = sum(e["fsm_transitions"] for e in entries)
    if service == "late":
        assert out_a and out_b and b"^" in out_a
    return report


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    assert len(os.sched_getaffinity(0)) == 1 and os.environ["PYTHONHASHSEED"] == "0"
    for service in sys.argv[1:]:
        assert service in ("dot", "picnic", "late")
        result = compare("." if service == "dot" else "samples", service)
        Path(f"cli-{service}.json").write_text(json.dumps(result, indent=2) + "\n")
