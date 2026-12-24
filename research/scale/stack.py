"""Combine calibrated rankers of a text model and a graph model; every development project is predicted by weights fitted on the others.

python stack.py --scores DIR... --labels DIR --out FILE
Input: scores-PROJECT.parquet with one column per model. Output: one CSV row per bug and rule with the worst tied rank of the best placed true method.
"""

import argparse
import csv
from collections import defaultdict
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from scipy.optimize import minimize

from train import labels, rank_of


def softmax(s):
    e = np.exp(s - s.max())
    return e / e.sum()


def load(folders, truth):
    """{bug: (hit, {model: score})}; tables of different runs are joined on the method number."""
    out = {}
    for folder in folders:
        for f in sorted(Path(folder).rglob("scores-*.parquet")):
            t = pq.read_table(f)
            case = t.column("case").combine_chunks()
            code, names = case.indices.to_numpy(), case.dictionary.to_pylist()
            cut = np.flatnonzero(np.diff(code)) + 1
            cols = {c: t.column(c).to_numpy() for c in t.column_names if c != "case"}
            for a, b in zip(np.r_[0, cut], np.r_[cut, len(code)]):
                key = names[code[a]]
                order = np.argsort(cols["method"][a:b])
                hit = cols["hit"][a:b][order]
                old = out.setdefault(key, (hit, {}))
                assert len(old[0]) == len(hit), key
                for c in cols:
                    if c not in ("method", "hit"):
                        old[1][c] = cols[c][a:b][order].astype(np.float64)
    return {k: v for k, v in out.items() if k in truth}


def state(r):
    """What is known about a bug before its fix: is there a stack, are there log places, how many methods are one call away."""
    i, z = r["info"], r["info"]["sizes"]
    return np.array([1.0, i["frame_methods"] > 0, i["emitters"] > 0, np.log1p(i["frame_methods"]) / 3, np.log1p(z["g_any<=1"]) / 6,
                     np.log1p(z["g_dep_sure"]) / 4, np.log1p(z.get("g_dep_data_field", 0)) / 2, np.log(i["methods"]) / 10])


def fit(f, x0, cases, decay):
    """Weights that maximise the probability of a true method at the first place."""
    def loss(w):
        return -sum(np.log(max(p[h].sum(), 1e-12)) for p, h in ((f(w, c), c["hit"]) for c in cases)) / len(cases) + decay * (w @ w)
    return minimize(loss, x0, method="L-BFGS-B", options={"maxiter": 60}).x


def rules(a, b):
    """Name -> (probability of every candidate under weights, first guess). a: text model, b: graph model."""
    pool = lambda w, c: softmax(np.exp(w[0]) * c[a] + np.exp(w[1]) * c[b])
    mix = lambda w, c: (lambda q: q * softmax(np.exp(w[0]) * c[b]) + (1 - q) * softmax(np.exp(w[1]) * c[a]))(1 / (1 + np.exp(-w[2])))
    gate = lambda w, c: (lambda q: q * softmax(np.exp(w[0]) * c[b]) + (1 - q) * softmax(np.exp(w[1]) * c[a]))(1 / (1 + np.exp(-w[2:] @ c["state"])))
    return {f"pool({a},{b})": (pool, np.zeros(2)), f"mix({a},{b})": (mix, np.zeros(3)), f"gate({a},{b})": (gate, np.zeros(10))}


def interleave(first, second):
    """Rank of every candidate when two lists are read in turn."""
    ra, rb = (np.argsort(np.argsort(-s, kind="stable"), kind="stable") for s in (first, second))
    return -np.minimum(2 * ra, 2 * rb + 1).astype(float)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--scores", nargs="+", required=True)
    p.add_argument("--labels", type=Path, required=True)
    p.add_argument("--pairs", nargs="+", default=["flat,graph", "flat,full"])
    p.add_argument("--decay", type=float, default=0.001)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    from train import projects
    dev = projects("dev")
    truth = labels(a.labels, set(dev))
    data = load(a.scores, truth)
    by = defaultdict(list)
    for k, (hit, cols) in data.items():
        by[truth[k]["project"]].append({"key": k, "hit": hit, "state": state(truth[k])} | cols)
    pairs = [tuple(x.split(",")) for x in a.pairs]
    with a.out.open("w", newline="") as h:
        w = csv.writer(h)
        w.writerow(["project", "case", "variant", "rank"])
        for project, cases in sorted(by.items()):
            seen = [c for q, cs in by.items() if q != project for c in cs if c["hit"].any()]
            weights = {n: (f, fit(f, x0, seen, a.decay)) for x, y in pairs for n, (f, x0) in rules(x, y).items()}
            print(project, {n: np.round(v[1], 2).tolist() for n, v in weights.items()}, flush=True)
            for c in cases:
                for n, (f, v) in weights.items():
                    w.writerow([project, c["key"], n, rank_of(f(v, c), c["hit"])])
                for x, y in pairs:
                    w.writerow([project, c["key"], f"turn({y},{x})", rank_of(interleave(c[y], c[x]), c["hit"])])
                for m in c:
                    if m not in ("key", "hit", "state"):
                        w.writerow([project, c["key"], m, rank_of(c[m], c["hit"])])


if __name__ == "__main__":
    main()
