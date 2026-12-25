"""Only a part of the methods is recorded, as in production. Does the call graph restore what the other methods did?

Level pXX: XX % of the methods are recorded, chosen by a hash of the name, the same methods in all bugs of a project and in all runs.
Level pkg: recorded are the methods that code of another package calls.
P (no edges): what is known about a recorded method, and the summary of the recorded methods of its class, file and package.
Q (edges): the same facts of the callers and callees, distances from executed methods, a walk from suspicious methods.
QC: Q with the targets of the edges exchanged inside one file.
"""

import collections
import glob
import gzip
import json
import os
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import control
import rank as R

LEVELS = ("p03", "p10", "p30", "pkg")
BASE = ("F", "E", "N")
VARIANTS = {f"flat_{s}": (*BASE, f"P_{s}") for s in LEVELS} | {f"graph_{s}": (*BASE, "GS", f"P_{s}", f"Q_{s}") for s in LEVELS}
VARIANTS |= {f"mixed_{s}": (*BASE, "GSC", f"P_{s}", f"QC_{s}") for s in ("p10", "p30")}


def recorded(methods, static, level, replicate):
    if level == "pkg":
        out = np.zeros(len(methods), bool)
        for u, v in static:
            out[v] |= methods[u]["pkg"] != methods[v]["pkg"]
        return out
    share = int(level[1:]) / 100
    draw = [zlib.crc32(f"{replicate}/{m['pkg']}.{m['cls']}.{m['name']}/{m['nparams']}".encode()) / 2**32 for m in methods]
    return np.array(draw) < share


def summary(keys, seen, ran, suspicion):
    """Recorded, executed, share executed and highest suspicion in the group of the method, without the method itself."""
    index = {k: i for i, k in enumerate(dict.fromkeys(keys))}
    g = np.array([index[k] for k in keys])
    a, b = np.bincount(g, seen)[g] - seen, np.bincount(g, ran)[g] - ran
    order = np.argsort(-suspicion, kind="stable")
    first, second = np.zeros(len(index)), np.zeros(len(index))
    owner = np.full(len(index), -1)
    for i in order[suspicion[order] > 0]:
        k = g[i]
        if owner[k] < 0:
            owner[k], first[k] = i, suspicion[i]
        elif second[k] == 0:
            second[k] = suspicion[i]
    top = np.where(owner[g] == np.arange(len(g)), second[g], first[g])
    return [a, b, np.divide(b, a, out=np.full(len(a), -1.0), where=a > 0), top]


def flat(methods, seen, ran, usual, suspicion):
    cols = [seen, ran, seen & ~ran, np.where(seen, usual, -1), np.where(seen, suspicion, -1)]
    s, r = seen.astype(float), ran.astype(float)
    for key in (lambda m: (m["pkg"], m["cls"]), lambda m: (m["pkg"], m["cls"].split("$")[0]), lambda m: m["pkg"]):
        cols += summary([key(m) for m in methods], s, r, suspicion)
    cols += [np.full(len(seen), np.log1p(r.sum())), np.full(len(seen), r.sum() / max(1, s.sum()))]
    return np.column_stack(cols).astype(np.float32)


def graph(n, edges, seen, ran, usual, suspicion, entry, frames):
    A = R.matrix(edges, np.ones(len(edges)), n).tocsr()
    A.data[:] = 1
    idle = seen & ~ran
    cols = []
    for M in (A.T.tocsr(), A):
        s, r = M @ seen.astype(float), M @ ran.astype(float)
        cols += [r, s - r, np.divide(r, s, out=np.full(n, -1.0), where=s > 0), M @ suspicion, M @ np.where(seen, usual, 0),
                 np.asarray(M.multiply(suspicion[None, :]).max(axis=1).todense()).ravel()]
    fwd, bwd, open_fwd = (collections.defaultdict(set) for _ in range(3))
    for u, v in edges:
        fwd[u].add(v)
        bwd[v].add(u)
        if not idle[u] and not idle[v]:
            open_fwd[u].add(v)
    hot = np.flatnonzero(ran).tolist()
    worst = np.flatnonzero(ran & (suspicion >= np.quantile(suspicion[ran], 0.9))).tolist() if ran.any() else []
    starts = set(entry) | {m for m, _, _ in frames}
    cols += [R.bfs(fwd, hot, n), R.bfs(bwd, hot, n), R.bfs(fwd, worst, n), R.bfs(bwd, worst, n), R.bfs(open_fwd, starts, n)]
    seeds = {int(m): float(suspicion[m]) for m in hot if suspicion[m] > 0}
    cols += [R.rwr(A, seeds, n), R.rwr(A + A.T, seeds, n), R.rwr(A.T.tocsr(), seeds, n)]
    return np.column_stack(cols).astype(np.float32)


def build_one(job):
    path, trace_path, out, replicate = job
    with gzip.open(path, "rt") as fh:
        rec = json.load(fh)
    if R.exclusion(rec) or not trace_path:
        return 0
    with gzip.open(trace_path, "rt") as fh:
        trace = json.load(fh)
    methods, n = rec["methods"], len(rec["methods"])
    if trace.get("status") != "ok" or trace["n_methods"] != n or not trace["runs"] or not trace["runs"][0]["nodes"]:
        return 0
    info, groups, y, train = R.features(rec)
    static = [tuple(e) for e in rec["static"]]
    ep = np.array([rec["counts"].get(str(i), (0, 0))[1] for i in range(n)], float)
    usual = np.minimum(1, ep / max(1, rec["tests_run"], int(ep.max())))
    executed = np.zeros(n, bool)
    executed[[int(k) for k in trace["runs"][0]["nodes"]]] = True
    rng = np.random.default_rng(sum(map(ord, rec["project"])) * 1000 + rec["bug"] + replicate)
    mixed = control.within_file(static, methods, rng)
    by_name = collections.defaultdict(list)
    for u, s in rec["sites"].items():
        for line, callee in s:
            by_name[int(u), callee].append(line)
    lines = [by_name.get((u, methods[v]["name"]), []) for u, v in static]
    data = {"F": groups["F"], "E": groups["E"], "GS": groups["GS"], "N": control.near_features(methods, rec["entry"]),
            "GSC": R.graph_features(n, mixed, lines, rec["frames"], rec["entry"])}
    info["recorded"], info["seen"] = {}, {}
    for level in LEVELS:
        seen = recorded(methods, static, level, replicate)
        ran = seen & executed
        suspicion = np.where(ran, 1 / (1 + usual), 0)
        facts = (seen, ran, usual, suspicion)
        data[f"P_{level}"] = flat(methods, *facts)
        data[f"Q_{level}"] = graph(n, static, *facts, rec["entry"], rec["frames"])
        if level in ("p10", "p30"):
            data[f"QC_{level}"] = graph(n, mixed, *facts, rec["entry"], rec["frames"])
        info["recorded"][level] = float(seen.mean())
        info["seen"][level] = bool(seen[rec["truth"]].any())
    name = f"{rec['project']}-{rec['bug']}"
    np.savez_compressed(Path(out) / f"{name}.npz", y=y, train=train, **data)
    Path(out, f"{name}.json").write_text(json.dumps(info))
    return 1


def features(records, out, replicate):
    Path(out).mkdir(exist_ok=True)
    found = {Path(p).name: p for d in records.split(",") for p in sorted(glob.glob(f"{d}/**/*.json.gz", recursive=True))}
    traces = {p.name: str(p) for p in Path("traces").rglob("*.json.gz")}
    with ProcessPoolExecutor(4) as pool:
        print("bugs", sum(pool.map(build_one, [(found[k], traces.get(k), out, int(replicate)) for k in sorted(found)])))


def train(feats, variant, replicate, out):
    R.VARIANTS = VARIANTS
    R.SEEDS = tuple(3 * int(replicate) - k for k in (2, 1, 0))
    R.train(feats, variant, out)
    Path(out, f"{variant}.csv").rename(Path(out, f"{variant}.r{replicate}.csv"))


if __name__ == "__main__":
    command, *args = sys.argv[1:]
    {"features": features, "train": train}[command](*args)
