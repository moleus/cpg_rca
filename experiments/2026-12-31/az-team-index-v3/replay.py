"""Rebuild Relay via the real CLI and check patch order. Run at the index pin."""
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess as sp
import sys
import tempfile
from importlib.metadata import version

from verify import BASE, ROOT, read, require, git, records

PATCH = {
    "T": "T/native.patch", "AC": "AC/fixed.patch", "delta": "AC/from-t.patch",
    "AK": "AK/hybrid.patch", "AN": "AN/entry.patch", "AL": "AL/comment-guard.patch",
    "AT": "AT/visibility.patch", "concat": "AT/concat.patch",
    "AS": "AS/subset.patch", "AH": "AH/integration.patch", "AG": "AG/compare.patch",
}
OLD = "a420a295b51645721ddcfb84da61d83941045bf5"


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def source(name):
    key, filename = name.split("/", 1)
    return read(records[key], filename)


def tree_hash(folder, pattern):
    hashes = {str(f.relative_to(folder)): hashlib.sha256(f.read_bytes()).hexdigest()
              for f in sorted(folder.rglob(pattern)) if f.is_file()}
    return hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()


def prepare(work):
    base = work / "base"
    for path in git("ls-tree", "-r", "--name-only", BASE, "--", "src", "builder.py",
                    "eval/metrics.py").decode().splitlines():
        write(base / path, git("cat-file", "blob", f"{BASE}:{path}"))
    write(work / "fixture/relay/export.dot", source("AC/results/export.dot"))
    historical = "research/flow/joern/compare.py"
    write(work / "old" / historical, git("cat-file", "blob", f"{OLD}:{historical}"))
    write(work / "ah/projection.py", source("AH/projection.py"))
    for key in ("AC", "AK", "AT", "AG"):
        for filename in records[key]["sha256"]:
            write(work / "tests" / key / filename, source(f"{key}/{filename}"))
    return base


def apply_series(start, dest, series):
    shutil.copytree(start, dest)
    for name in series.split():
        command = (["patch", "--batch", "--forward", "--fuzz=0", "-p1"] if name == "AL"
                   else ["git", "apply", "--no-index"])
        run = sp.run(command, input=source(PATCH[name]), cwd=dest, capture_output=True,
                     env=dict(os.environ, LC_ALL="C"))
        if run.returncode:
            error = (run.stderr + run.stdout).decode()
            require("patch failed:" in error, error)
            return error.split("patch failed: ", 1)[1].splitlines()[0]
        if name == "AN":
            write(dest / "src/offline/stack_fsm.py", source("AN/stack_fsm.py"))
    for f in dest.rglob("*.py"):
        compile(f.read_bytes(), str(f), "exec")
    return "ok"


def check_orders(work, base):
    errors = {
        "AK": "src/offline/flow.py:307", "T AC": "src/offline/flow.py:6",
        "AC AT": "src/offline/flow.py:233", "AT AC": "src/offline/flow.py:232",
        "AC AK AT": "src/offline/flow.py:233", "AN AT": "builder.py:176",
        "AT AN": "builder.py:176", "AL AT": "builder.py:1",
    }
    starts = {"AS": work / "ah", "AG": work / "old"}
    paths = ["T delta", "AC", "AC AK", "AL", "AN", "AC AN", "AT concat",
             "AC AK AN", "AL AC AK AN", "AC AK AN AL", "AT AL", "AH", "AS", "AG"]
    result = {}
    for series in paths + list(errors):
        dest = work / series
        first = apply_series(starts.get(series, base), dest, series)
        require(first == errors.get(series, "ok"), f"{series}: {first}")
        result[series] = first
    for a, b in [("T delta", "AC"), ("AL AC AK AN", "AC AK AN AL")]:
        require(tree_hash(work/a, "*.py") == tree_hash(work/b, "*.py"), f"{a} != {b}")
    return result


def builder(work, series, depth=None, logs=False):
    env = dict(os.environ, PYTHONHASHSEED="0", CPG_RCA_RETURN_LOGS=str(int(logs)),
               CPG_RCA_PRINT_CONCAT=str(int(logs)))
    args = [sys.executable, "-B", str(work/series/"builder.py"), "--services-dir", "fixture",
            "--service", "relay", "--output-dir", "out", "--flow-max-depth", "5"]
    if depth is not None:
        args += ["--fsm-stack-depth", str(depth)]
    run = sp.run(args, cwd=work, env=env, capture_output=True, text=True)
    require(run.returncode == 0, run.stderr)
    output = work / "out"
    folder = output / "relay"
    summary = json.loads((folder/"summary.json").read_bytes())
    require(json.loads((output/"services_index.json").read_bytes()) == [summary], "services")
    require([summary[k] for k in ("nodes", "edges", "templates", "entrypoints_ok",
                                  "entrypoints_error")] == [507, 1885, 13, 5, 0], str(summary))
    rows = json.loads((folder / "index.json").read_bytes())
    require(len(rows) == 5 and len(list(output.rglob("*.json"))) == 14, "files or roots")
    for row in rows:
        require(row["status"] == "ok", str(row))
        fsm = json.loads((folder / row["fsm_file"]).read_bytes())
        flow = json.loads((folder / row["flow_file"]).read_bytes())
        require(len(fsm["states"]) == row["fsm_states"] and
                len(fsm["transitions"]) == row["fsm_transitions"] and
                len(flow["methods"]) == row["reachable_methods"], "index != JSON")
    result = {"sha256": tree_hash(output, "*.json"),
              "roots": [r["entrypoint_full_name"] for r in rows]}
    for field in ("reachable_methods", "fsm_states", "fsm_transitions"):
        result[field] = sum(row[field] for row in rows)
    # Only the output directory inside this newly created temporary tree.
    shutil.rmtree(output)
    return result


def main(work):
    deps = {name: version(name) for name in ("networkx", "pydot", "pyparsing",
                                             "tree-sitter", "tree-sitter-java", "numpy")}
    base = prepare(work)
    orders = check_orders(work, base)
    cases = {"base": ("base",), "AL": ("AL",), "AC": ("AC",), "AC AK": ("AC AK",),
             "AN off": ("AN",), "AN 8": ("AN", 8), "AC AN 8": ("AC AN", 8),
             "AT off": ("AT concat",), "AT on": ("AT concat", None, True),
             "AC AK AN 8": ("AC AK AN", 8), "AL AC AK AN 8": ("AL AC AK AN", 8)}
    results = {}
    for trial in range(2):
        for name in (list(cases) if not trial else reversed(cases)):
            print(f"Relay {trial+1}/2 {name}", file=sys.stderr, flush=True)
            data = builder(work, *cases[name])
            if not trial:
                results[name] = data
            require(data == results[name], f"repeat mismatch: {name}")
        for key, command in [("AC", ["-m", "unittest", "-v", "test_ac", "test_results"]),
                             ("AK", ["verify.py", "results"]), ("AT", ["verify.py", "results"]),
                             ("AG", [str(work / "tests/AG/verify.py")])]:
            sp.run([sys.executable, "-B", *command], cwd=ROOT if key == "AG" else work/"tests"/key,
                   env=dict(os.environ, PYTHONHASHSEED=str(trial)), check=True, stdout=sys.stderr)
    results_roots = results["base"]["roots"]
    for name, data in results.items():
        require(data.pop("roots") == results_roots, name)
    for name in ("AL", "AN off", "AT off"):
        require(results[name] == results["base"], name)
    require(results["AC AK AN 8"] == results["AL AC AK AN 8"], "AL changed combined output")
    for name, methods in [("base", 12), ("AC", 16), ("AC AK", 17)]:
        row = results[name]
        require((row["reachable_methods"], row["fsm_states"], row["fsm_transitions"]) ==
                (methods, 19, 20), name)
    return dict(python=platform.python_version(), dependencies=deps, patch_order=orders,
                relay_repetitions=2, relay_roots=len(results_roots), relay=results,
                checks_per_pass={"AC": 13, "AG": 12, "AK": "verified", "AT": "verified"})


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(main(Path(tmp)), indent=2, sort_keys=True))
