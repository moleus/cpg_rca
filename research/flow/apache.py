"""Does the dependence graph lead from the observed line to the method changed by the fix? One line per bug.

python apache.py --name kafka --labels DIR --work work --out out [--limit 48 --part 0/2 --jobs 3 --fixed]
"""

import argparse
import gzip
import json
import subprocess
import sys
import time
import traceback
from collections import defaultdict
from multiprocessing import Process
from pathlib import Path

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent / "scale")]

import numpy as np

import features
import flowfacts
import javafacts
import llm_input
import observe
import project
from flowgraph import FlowGraph
from javafacts import M_FLAGS, M_NAME, M_PARAMS, F_ABSTRACT, F_FIELD
from snapshot import Snapshot, production

FAR = 99


class Loader:
    """Parsed files of one commit, kept between commits of the same project."""

    def __init__(self, repo):
        self.repo, self.blobs, self.facts, self.flows, self.cache = repo, project.Blobs(repo), {}, {}, features.FileCache()

    def file(self, sha):
        if sha not in self.facts:
            try:
                self.facts[sha] = javafacts.parse(self.blobs(sha))
            except (RecursionError, AttributeError, IndexError, TypeError):
                self.facts[sha] = ("", [], [], [])
        return self.facts[sha]

    def flow(self, sha):
        if sha not in self.flows:
            try:
                self.flows[sha] = flowfacts.parse(self.blobs(sha)) if self.file(sha)[3] else ([], {}, {}, {})
            except (RecursionError, AttributeError, IndexError, TypeError) as e:
                print("flow facts failed", sha, repr(e)[:200], file=sys.stderr)
                empty = flowfacts.Facts((), {}, {}, {}, [], {}, [], [], [], [], [])
                self.flows[sha] = ([empty] * len(self.file(sha)[3]), {}, {}, {})
        return self.flows[sha]

    def commit(self, commit, observed):
        files, others = [], defaultdict(list)
        for line in project.git(self.repo, "ls-tree", "-r", commit).decode("utf8", "replace").splitlines():
            meta, path = line.split("\t", 1)
            if path.endswith(".java") and meta.startswith("100"):
                (files if production(path) else others[path.rsplit("/", 1)[-1]]).append((path, meta.split()[2]))
        tests = project.test_sources(observed, others)
        for path, sha in list(tests.items()):
            tests.update(project.parents_of(self.file(sha), path, others))
        files += sorted(tests.items())
        keep = {s for _, s in files}
        for memo in (self.facts, self.flows):
            for s in [s for s in memo if s not in keep]:
                del memo[s]
        self.cache.keep(keep)
        snap = Snapshot([(p, self.file(s)) for p, s in files])
        snap.build()
        case = features.Case(snap, [s for _, s in files], self.cache, observed, "", self.blobs)
        return snap, case, FlowGraph(snap, [self.flow(s) for _, s in files])


def starts_of(case):
    """Observed places as starts of the walk, and the known callers from the stacks."""
    frames, emitters = case.frames(), case.emitters()
    starts, known, last = [], {}, {}
    for b, i, k, mid, at, callee in frames:
        starts.append((mid, at, k == 0, min(0.2 * k, 3)))
        if b in last and last[b][0] == k - 1:
            known.setdefault(last[b][1], (mid, at, callee))
        last[b] = (k, mid)
    for mid, (score, level, j, line) in sorted(emitters.items(), key=lambda x: (-x[1][1], -x[1][0]))[:20]:
        starts.append((mid, line, True, 0.5 if frames else 0.0))
    return starts, known


def places(cost, truth, skip, n):
    """Number of methods to read until the first true one: best and worst order of equal costs."""
    got = [cost[t] for t in truth if t in cost]
    if not got:
        return None
    c = min(got)
    same = sum(1 for m, v in cost.items() if m not in skip and v == c)
    before = sum(1 for m, v in cost.items() if m not in skip and v < c)
    return [round(c, 2), before + 1, before + same]


def label(snap, mid):
    m = snap.m(mid)
    return (snap.path(mid), snap.type_facts(snap.m_type[mid])[0], m[M_NAME], tuple(m[M_PARAMS]))


def study(loader, r, fixed):
    observed = observe.parse(r["text"])
    snap, case, graph = loader.commit(r["parent"], observed)
    case.matrices()
    starts, known = starts_of(case)
    if not starts:
        return None
    truth = {t["method"] for t in r["truth"]}
    seen = {s[0] for s in starts}
    readable = {int(m) for m in np.flatnonzero(case.body)}
    t0 = time.time()
    cost = {m: c for m, c in graph.slice(starts, known).items() if m in readable}
    silent = {m: c for m, c in graph.silent().items() if m in readable}
    wide = {m: min(cost.get(m, FAR), silent.get(m, FAR)) for m in cost.keys() | silent.keys()}
    out = {"key": r["key"], "project": r["project"], "n": len(readable), "truth": [snap.type_facts(snap.m_type[t])[0] + "." + snap.m(t)[M_NAME] for t in truth],
           "starts": len(starts), "frames": len(known), "seconds": round(time.time() - t0, 2), "full": graph.exhausted,
           "flow": places(cost, truth, seen, len(readable)), "flow_size": len(cost),
           "wide": places(wide, truth, seen, 0), "wide_size": len(wide),
           "sizes": [sum(1 for v in cost.values() if v <= x) for x in (1, 2, 3, 4, 6, 8, 12)]}
    for name, g in (("calls", case.both), ("old", case.both + case.data + case.data.T)):
        d = case.distance(g.tocsr(), seen, 12)
        near = {int(m): float(d[m]) for m in np.flatnonzero(d < FAR) if int(m) in readable}
        out[name], out[name + "_size"] = places(near, truth, seen, len(readable)), len(near)
    if out["flow"]:
        best = min((cost[t], t) for t in truth if t in cost)[1]
        nodes = [x for x in graph.best if x[0] != "F" and x[1] == best]
        if nodes:
            short = lambda x: x[0] + ":" + (snap.type_facts(x[1][0])[0] + "." + x[1][1] if x[0] == "F" else snap.type_facts(snap.m_type[x[1]])[0] + "."
                                            + snap.m(x[1])[M_NAME] + "".join("/" + str(y) for y in x[2:]))
            out["why"] = [short(x) for x in graph.why(min(nodes, key=lambda x: graph.best[x]))]
    if fixed and not out["flow"]:
        names = {label(snap, t) for t in truth}
        snap, case, graph = loader.commit(r["fix"], observed)
        starts, known = starts_of(case)
        truth = {m for m in range(snap.n) if label(snap, m) in names}
        out["fixed"] = places(graph.slice(starts, known), truth, {s[0] for s in starts}, 0) if truth and starts else None
    return out


def run(repo, rows, path, fixed):
    loader = Loader(repo)
    with path.open("w") as h:
        for r in rows:
            t0 = time.time()
            try:
                x = study(loader, r, fixed)
                if x:
                    x["total"] = round(time.time() - t0, 1)
                    h.write(json.dumps(x) + "\n")
                    h.flush()
                    print(x["key"], "flow", x["flow"], "of", x["flow_size"], "old", x["old"], "of", x["old_size"], x["total"], "s", flush=True)
            except Exception:
                print("FAILED", r["key"], file=sys.stderr)
                traceback.print_exc()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--name", required=True)
    p.add_argument("--labels", type=Path, required=True)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--part", default="0/1")
    p.add_argument("--jobs", type=int, default=3)
    p.add_argument("--fixed", action="store_true")
    a = p.parse_args()
    sys.setrecursionlimit(20000)
    conf = {k: v for part in json.loads((HERE.parent / "scale/projects.json").read_text()).values() for k, v in part.items()}[a.name]
    rows = {}
    for f in sorted(a.labels.rglob(f"labels-{a.name}-*.jsonl*")):
        with (gzip.open(f, "rt") if f.suffix == ".gz" else f.open()) as h:
            for r in map(json.loads, h):
                if 1 <= len(r["truth"]) <= 10 and not any(t["observed"] for t in r["truth"]) and (r["info"]["frames"] or r["info"]["emitters"]):
                    rows[r["key"]] = r
    keys = sorted(rows, key=lambda k: (rows[k]["created"], k))
    if a.limit and len(keys) > a.limit:
        keys = [keys[int(i * len(keys) / a.limit)] for i in range(a.limit)]
    i, n = map(int, a.part.split("/"))
    size = -(-len(keys) // n)
    keys = keys[i * size:(i + 1) * size]
    text = llm_input.descriptions(keys)
    rows = [rows[k] | {"text": text[k]} for k in keys if k in text]
    a.work.mkdir(parents=True, exist_ok=True)
    a.out.mkdir(parents=True, exist_ok=True)
    repo = a.work / f"{a.name}.git"
    if not repo.exists():
        subprocess.run(["git", "clone", "-q", "--bare", f"https://github.com/{conf['repo']}.git", str(repo)], check=True)
    print(a.name, len(rows), "bugs", flush=True)
    step = -(-len(rows) // a.jobs) or 1
    ps = [Process(target=run, args=(repo, rows[j * step:(j + 1) * step], a.out / f"flow-{a.name}-{i}-{j}.jsonl", a.fixed)) for j in range(a.jobs)]
    for x in ps:
        x.start()
    for x in ps:
        x.join()


if __name__ == "__main__":
    main()
