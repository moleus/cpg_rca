"""Defects4J: does the walk from the failing line of the test reach the changed method, and does pruning by execution keep it?

python d4j.py --shard 0 --shards 20 --records DIR --traces DIR --out out     (needs D4J_HOME)
"""

import argparse
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent / "scale")]

import flowfacts
import javafacts
from apache import places
from flowgraph import FlowGraph
from javafacts import F_ABSTRACT, F_FIELD, M_END, M_FLAGS, M_NAME, M_START
from snapshot import Snapshot

D4J = Path(os.environ.get("D4J_HOME", "defects4j"))
FRAME = re.compile(r"^\s*at ([\w.$]+)\.([\w$<>]+)\(([^():]*)(?::(\d+))?\)")


def tool(*args):
    return subprocess.run([str(D4J / "framework/bin/defects4j"), *args], check=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True).stdout


def stack(project, bug):
    """Frames of the first failing test, innermost first; a cause comes before the exception that wraps it."""
    text = (D4J / "framework/projects" / project / "trigger_tests" / bug).read_bytes().decode("utf8", "replace")
    block = re.split(r"(?m)^--- ", text)[1]
    out = []
    for part in block.split("Caused by:"):
        out.append([(m.group(1), m.group(2), int(m.group(4) or 0)) for m in map(FRAME.match, part.split("\n")) if m])
    return [x for x in out[::-1] if x]


def triggers(project, bug):
    text = (D4J / "framework/projects" / project / "trigger_tests" / bug).read_bytes().decode("utf8", "replace")
    return re.search(r"(?m)^--- (\S+?)::(\S+)", text).groups()


def study(job):
    name, hard, record, trace, out = job
    project, bug = name.rsplit("-", 1)
    work = Path(tempfile.mkdtemp(prefix=name)) / "w"
    t0 = time.time()
    try:
        tool("checkout", "-p", project, "-v", bug + "b", "-w", str(work))
        roots = [work / tool("export", "-p", p, "-w", str(work)).strip().split("\n")[-1] for p in ("dir.src.classes", "dir.src.tests")]
        rec = json.load(gzip.open(record, "rt"))
        run = json.load(gzip.open(trace, "rt"))["runs"][0]
        files, flows, tests = [], [], set()
        for i, root in enumerate(roots):
            for p in sorted(root.rglob("*.java")):
                data = p.read_bytes()
                rel = ("T/" if i else "") + p.relative_to(root).as_posix()
                try:
                    a, b = javafacts.parse(data), flowfacts.parse(data)
                except (RecursionError, AttributeError, IndexError, TypeError):
                    print("not parsed", name, rel, file=sys.stderr)
                    continue
                files.append((rel, a))
                flows.append(b)
        snap = Snapshot(files)
        snap.build()
        graph = FlowGraph(snap, flows)
        ids = {(snap.path(m), snap.m(m)[M_START], snap.m(m)[M_NAME]): m for m in range(snap.n)}
        here = [ids.get((m["file"], m["start"], m["name"]), -1) for m in rec["methods"]]
        truth = {here[t] for t in rec["truth"]} - {-1}
        ran = {here[int(k)] for k in run["nodes"]} - {-1}
        starts, known, seen, top = [], {}, set(), True
        for block in stack(project, bug):
            before = None
            for cls, method, line in block:
                mid = snap.find_frame(cls, method, line)
                if mid < 0:
                    continue
                starts.append((mid, line, top, 0.0 if top else min(0.2 * len(starts), 3)))
                top = False
                if before is not None:
                    known.setdefault(before[0], (mid, line, before[1]))
                before = (mid, snap.m(mid)[M_NAME])
                seen.add(mid)
        if not starts:
            cls, method = triggers(project, bug)
            for m in range(snap.n):
                if snap.m(m)[M_NAME] == method and snap.path(m) == "T/" + cls.replace(".", "/") + ".java":
                    starts.append((m, 0, True, 0.0))
                    seen.add(m)
        readable = {m for m in range(snap.n) if not snap.path(m).startswith("T/") and not snap.m(m)[M_FLAGS] & (F_ABSTRACT | F_FIELD)}
        homes = {snap.path(m) for m in seen}
        barred = {m for m in range(snap.n) if snap.path(m).startswith("T/") and snap.path(m) not in homes}
        cost = {m: c for m, c in graph.slice(starts, known, barred=barred).items() if m in readable}
        both = {m: c for m, c in cost.items() if m in ran}
        silent = {m: c for m, c in graph.silent().items() if m in readable}
        wide = {m: min(cost.get(m, 99), silent.get(m, 99)) for m in cost.keys() | silent.keys()}
        run_wide = {m: c for m, c in wide.items() if m in ran}
        label = lambda m: snap.type_facts(snap.m_type[m])[0] + "." + snap.m(m)[M_NAME]
        real = {(here[u], here[v]) for u, v, _ in run["edges"]} if run["edges"] else set()
        real = {(u, v) for u, v in real if u >= 0 and v >= 0 and u != v}
        ours = {(u, v) for u, v in real if graph.can_call(u, v)}
        lost = sorted(real - ours)
        library = [(u, v) for u, v in lost if snap.m(v)[M_NAME] in ("hashCode", "equals", "compare", "compareTo", "toString", "iterator", "next", "hasNext", "close", "run",
                                                                    "call", "apply", "accept", "test", "get") or graph.outside(snap.m_type[v])]
        lost = [e for e in lost if e not in set(library)]
        reach, front = set(), [s[0] for s in starts] + [m for m in ran if not any(v == m for _, v in real)]
        while front:
            m = front.pop()
            if m not in reach:
                reach.add(m)
                front += [t for ts in snap.targets_of.get(m, ()) for t in ts] + graph.implicit.get(m, [])
        x = {"key": name, "edges": len(real), "edges_lost": len(lost), "edges_library": len(library), "lost": [label(u) + " -> " + label(v) for u, v in lost[:12]], "unreachable": len(ran - reach),
             "hard": hard, "n": len(readable), "truth": [label(t) for t in truth], "starts": [label(s[0]) + f":{s[1]}" for s in starts][:6],
             "ran": len(ran), "ran_truth": bool(truth & ran), "flow": places(cost, truth, set(), 0), "flow_size": len(cost), "full": graph.exhausted, "beyond_limit": graph.cut,
             "both": places(both, truth, set(), 0), "both_size": len(both),
             "wide": places(wide, truth, set(), 0), "wide_size": len(wide), "run_wide": places(run_wide, truth, set(), 0), "run_wide_size": len(run_wide), "seconds": round(time.time() - t0, 1)}
        Path(out, name + ".json").write_text(json.dumps(x))
        print(name, "flow", x["flow"], "of", len(cost), "with run", x["both"], "of", len(both), "ran", len(ran), x["seconds"], "s", flush=True)
    except Exception:
        print("FAILED", name, flush=True)
        traceback.print_exc()
    finally:
        shutil.rmtree(work.parent, ignore_errors=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--shard", type=int, default=0)
    p.add_argument("--shards", type=int, default=1)
    p.add_argument("--records", type=Path, required=True)
    p.add_argument("--traces", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    sys.setrecursionlimit(20000)
    a.out.mkdir(parents=True, exist_ok=True)
    records = {f.name.split(".")[0]: str(f) for f in sorted(a.records.rglob("*.json.gz"))}
    traces = {f.name.split(".")[0]: str(f) for f in a.traces.rglob("*.json.gz")}
    bugs = json.loads((HERE / "D4J.json").read_text())
    jobs = [(k, h, records[k], traces[k], str(a.out)) for k, h in list(bugs.items())[a.shard::a.shards] if k in records and k in traces]
    print(len(jobs), "bugs", flush=True)
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(study, jobs))


if __name__ == "__main__":
    main()
