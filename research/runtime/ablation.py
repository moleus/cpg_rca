"""Ablation of the sources of information without test names. Letters of a variant:

T text, stack, entry calls and their neighbourhood. G static call graph. R facts of the normal runs alone.
A methods of the failing run before the failure. D details of the failing run: number of calls, order, depth.
S failing run compared with the normal runs: spectrum of the tests and frequency of calls (with the facts R).
"""

import collections
import glob
import gzip
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import control
import rank as R
import rank2

LETTER = {"T": ("F", "E", "N"), "G": ("GS",), "R": ("R",), "A": ("E1",), "D": ("OR",), "S": ("R", "SP1", "FQ")}
NAMES = ("T", "TG", "TR", "TGR", "TA", "TGA", "TAD", "TGAD", "TAS", "TGAS", "TADS", "TGADS")
VARIANTS = {k: tuple(dict.fromkeys(g for c in k for g in LETTER[c])) for k in NAMES}
# Number of recorded normal runs; perm: all of them, permuted between the methods of the failing run.
SAMPLES = (3, 10, 30, 100, 1000)
VARIANTS |= {f"N{k}": ("F", "E", "N", "E1", f"SN{k}") for k in (*SAMPLES, "all", "perm")}


def normal(rec, q, e1, ep, passing, n, k, rng):
    """What k random normal runs tell about the methods. Each method is thinned on its own, so runs share no methods beyond chance."""
    if k != "all":
        seen = rng.hypergeometric(ep.astype(int), (passing - ep).astype(int), min(k, passing)) if k != "perm" else ep
        size = min(k, passing) if k != "perm" else passing
    else:
        seen, size = ep, passing
    now, usual = np.zeros(n), np.zeros(n)
    for m, v in q.items():
        now[m] = v[0]
    for m, (count, tests) in rec["counts"].items():
        usual[int(m)] = count / max(1, tests)
    usual = np.where(seen > 0, usual, 0)
    ratio = np.where(now > 0, np.log1p(now) - np.log1p(usual), 0)
    out = np.hstack([rank2.spectrum_features(e1, seen.astype(float), 1, max(1, size)),
                     np.column_stack([seen > 0, np.log1p(now), np.log1p(usual), ratio, np.abs(ratio)])]).astype(np.float32)
    if k == "perm":
        ran = np.flatnonzero(e1 > 0)
        out[ran] = out[rng.permutation(ran)]
    return out


def frequency(rec, q, n):
    """Calls in the failing run against the mean number of calls in a normal run that executes the method."""
    now, usual = np.zeros(n), np.zeros(n)
    for m, v in q.items():
        now[m] = v[0]
    for k, (count, tests) in rec["counts"].items():
        usual[int(k)] = count / max(1, tests)
    ratio = np.where(now > 0, np.log1p(now) - np.log1p(usual), 0)
    return np.column_stack([np.log1p(now), np.log1p(usual), ratio, np.abs(ratio), (now > 0) & (usual == 0)]).astype(np.float32)


def build_one(job):
    path, trace_path, out = job
    with gzip.open(path, "rt") as fh:
        rec = json.load(fh)
    if R.exclusion(rec) or not trace_path:
        return 0
    with gzip.open(trace_path, "rt") as fh:
        trace = json.load(fh)
    n = len(rec["methods"])
    if trace.get("status") != "ok" or trace["n_methods"] != n or not trace["runs"] or not trace["runs"][0]["nodes"]:
        return 0
    info, groups, y, train = R.features(rec)
    ep = np.array([rec["counts"].get(str(i), (0, 0))[1] for i in range(n)], float)
    passing = max(1, rec["tests_run"], int(ep.max()))
    more, extra = rank2.traced_groups(rec, trace, n, [tuple(e) for e in rec["static"]], [[] for _ in rec["static"]], rec["frames"], rec["entry"],
                                      np.zeros(n), ep, 1, passing, np.random.default_rng(0))
    q = {int(k): v for k, v in trace["runs"][0]["nodes"].items()}
    name = f"{rec['project']}-{rec['bug']}"
    rng = np.random.default_rng(sum(map(ord, rec["project"])) * 1000 + rec["bug"] + int(os.environ.get("PYTHONHASHSEED", 0)))
    runs = {f"SN{k}": normal(rec, q, extra["e1"], np.minimum(ep, passing), passing, n, k, rng) for k in (*SAMPLES, "all", "perm")}
    np.savez_compressed(Path(out) / f"{name}.npz", y=y, train=train, F=groups["F"], E=groups["E"], GS=groups["GS"], R=groups["R"],
                        N=control.near_features(rec["methods"], rec["entry"]), E1=more["E1"], OR=more["OR"],
                        SP1=rank2.spectrum_features(extra["e1"], ep, 1, passing), FQ=frequency(rec, q, n), **runs)
    Path(out, f"{name}.json").write_text(json.dumps(info))
    return 1


def features(records, out):
    Path(out).mkdir(exist_ok=True)
    found = {Path(p).name: p for d in records.split(",") for p in sorted(glob.glob(f"{d}/**/*.json.gz", recursive=True))}
    traces = {p.name: str(p) for p in Path("traces").rglob("*.json.gz")}
    with ProcessPoolExecutor(4) as pool:
        print("bugs", sum(pool.map(build_one, [(found[k], traces.get(k), out) for k in sorted(found)])))


def train(feats, variant, replicate, out):
    R.VARIANTS = VARIANTS
    R.SEEDS = (1, 2, 3) if replicate == "1" else (4, 5, 6)
    R.train(feats, variant, out)
    Path(out, f"{variant}.csv").rename(Path(out, f"{variant}.r{replicate}.csv"))


if __name__ == "__main__":
    command, *args = sys.argv[1:]
    {"features": features, "train": train}[command](*args)
