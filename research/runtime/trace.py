"""Per bug: what the triggering tests execute, in which order, and the control group of passing tests."""

import argparse
import collections
import glob
import gzip
import json
import os
import shutil
import tempfile
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import collect as C


def dumps(d):
    """Merge the trace and control lines of all JVM dumps, keyed by method."""
    nodes, edges, control, tests, end, frozen = {}, collections.Counter(), collections.Counter(), 0, 0, False
    files = [Path(path).read_text(errors="replace").split("\n") for path in glob.glob(f"{d}/*.tsv")]
    # Build steps run under the agent too; in trace mode only the JVM that ran the test freezes its record.
    tested = [f for f in files if any(line.startswith("QE") and line.endswith("true") for line in f)]
    for lines in tested or files:
        keys, counts = {}, {}
        for line in lines:
            p = line.split("\t")
            if p[0] == "N":
                keys[int(p[1])] = p[2]
                counts[int(p[1])] = int(p[3])
            elif p[0] == "E" and len(p) == 4:
                a, b = keys.get(int(p[1])), keys.get(int(p[2]))
                if a and b:
                    edges[(a, b)] += int(p[3])
            elif p[0] == "CT":
                tests += int(p[1])
            elif p[0] == "C" and int(p[1]) in keys:
                control[keys[int(p[1])]] += int(p[2])
            elif p[0] == "QE":
                end, frozen = max(end, int(p[1])), frozen or p[2] == "true"
            elif p[0] == "Q" and int(p[1]) in keys:
                nodes[keys[int(p[1])]] = [counts[int(p[1])], int(p[2]), int(p[3]), int(p[4]), int(p[5])]
    return nodes, edges, control, tests, end, frozen


def trace(project, bug, outdir):
    started = time.time()
    rec = {"project": project, "bug": bug, "status": "error"}
    scratch = Path(tempfile.mkdtemp(prefix=f"{project}{bug}-"))
    work = scratch / "work"
    try:
        code, out = C.d4j(["checkout", "-p", project, "-v", f"{bug}b", "-w", str(work)])
        if code:
            raise RuntimeError("checkout: " + out[-2000:])
        src_dir, test_dir = work / C.export(work, "dir.src.classes"), work / C.export(work, "dir.src.tests")
        triggers = [t for t in C.export(work, "tests.trigger").split("\n") if t]
        src, tests = C.Sources(src_dir), C.Sources(test_dir)
        methods, by_file = C.method_table(src)
        meta = C.D4J / "framework/projects" / project
        text = (meta / "trigger_tests" / str(bug)).read_bytes().decode("utf8", "replace")
        if project == "JacksonDatabind":
            C.disambiguate_module(work)
        if project == "Closure":
            C.keep_line_numbers(work)
        code, out = C.d4j(["compile", "-w", str(work)])
        if code:
            raise RuntimeError("compile: " + out[-2000:])
        bin_dir, bin_tests = work / C.export(work, "dir.bin.classes"), work / C.export(work, "dir.bin.tests")
        index = C.Bytecode([bin_tests, bin_dir], scratch)
        sid = {}
        for key in index.methods:
            if index.classes.get(key.split(" ")[0], (0, 0, 0, 0))[3] == 1:
                sid[key] = index.source_id(key, methods, by_file)
        prod = set(src.top_level())
        top = set()
        for block in C.traces_of(text, triggers):
            position = 0
            for head, frames in reversed(block["chain"]):
                for cls, name, file, line in frames:
                    if cls.split("$")[0] not in prod:
                        continue
                    rel = "/".join(cls.split("$")[0].split(".")[:-1] + [file])
                    m = C.locate(methods, by_file.get(rel, ()), [line] if line else [], name)
                    if m is not None and position == 0:
                        top.add(m)
                    position += 1
        targets = sorted(k for k, v in sid.items() if v in top)

        conf = scratch / "conf"
        conf.mkdir()
        (conf / "prod").write_text("\n".join(sorted(prod)))
        (conf / "test").write_text("\n".join(tests.top_level()))
        env = dict(os.environ, JAVA_TOOL_OPTIONS=f"-javaagent:{C.AGENT / 'agent.jar'}={conf}")
        (conf / "trace").write_text("")
        (conf / "skip").write_text("")
        runs = []
        for i, t in enumerate(triggers[:5]):
            d = scratch / f"run{i}"
            d.mkdir()
            (conf / "out").write_text(str(d))
            C.d4j(["test", "-w", str(work), "-t", t], timeout=600, env=env)
            nodes, edges, _, _, end, frozen = dumps(d)
            mapped, calls = {}, collections.Counter()
            for key, (count, first, last, left, depth) in nodes.items():
                v = sid.get(key)
                if v is None:
                    continue
                old = mapped.get(v)
                mapped[v] = [count, first, last, left, depth] if old is None else [
                    old[0] + count, min(old[1], first), max(old[2], last), max(old[3], left), depth if last > old[2] else old[4]]
            for (a, b), n in edges.items():
                u, v = sid.get(a), sid.get(b)
                if u is not None and v is not None and u != v:
                    calls[(u, v)] += n
            runs.append({"test": t, "nodes": mapped, "edges": [[u, v, n] for (u, v), n in sorted(calls.items())],
                         "end": end, "cut_at_test_end": frozen})

        control, control_tests, suite = collections.Counter(), 0, 0
        if targets:
            (conf / "trace").unlink()
            (conf / "targets").write_text("\n".join(targets))
            skip = set()
            for t in triggers:
                cls, name = t.split("::")
                skip.add(f"{tests.declaring(cls, name) or cls}.{name}")
            (conf / "skip").write_text("\n".join(sorted(skip)))
            d = scratch / "suite"
            d.mkdir()
            (conf / "out").write_text(str(d))
            suite, _ = C.d4j(["test", "-w", str(work)], timeout=2400, env=env)
            _, _, by_key, control_tests, _, _ = dumps(d)
            for key, n in by_key.items():
                v = sid.get(key)
                if v is not None:
                    control[v] = max(control[v], n)
        rec.update(status="ok" if runs and runs[0]["nodes"] else "no_trace", n_methods=len(methods), runs=runs,
                   top_frames=sorted(top), ctl=control, ctl_tests=control_tests, suite_code=suite)
    except Exception:
        rec["error"] = traceback.format_exc()[-3000:]
    rec["seconds"] = round(time.time() - started)
    with gzip.open(Path(outdir) / f"{project}-{bug}.json.gz", "wt") as fh:
        json.dump(rec, fh)
    shutil.rmtree(scratch, ignore_errors=True)
    first = rec.get("runs") or [{"nodes": {}}]
    print(project, bug, rec["status"], "executed", len(first[0]["nodes"]), "cut", first[0].get("cut_at_test_end"),
          "ctl", rec.get("ctl_tests"), "of top", len(rec.get("top_frames", [])), "sec", rec["seconds"],
          rec.get("error", "")[-500:], flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--shards", type=int, default=10)
    ap.add_argument("--bugs", default="")
    ap.add_argument("--out", default="traces")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--budget-minutes", type=int, default=75)
    a = ap.parse_args()
    Path(a.out).mkdir(exist_ok=True)
    listed = [(b.split("-")[0], int(b.split("-")[1])) for b in a.bugs.split(",") if b]
    todo = (listed or C.active_bugs())[a.shard::a.shards]
    deadline = time.time() + a.budget_minutes * 60

    def one(item):
        if time.time() < deadline:
            trace(*item, a.out)
        else:
            print("skipped, out of time", item, flush=True)

    with ThreadPoolExecutor(a.jobs) as pool:
        list(pool.map(one, todo))
