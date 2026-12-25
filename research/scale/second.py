"""Second ranking after the language model has answered. python second.py --data DIR --out OUT --fold N [--fit 1 2 --test 1 2]

The project of a test bug is never in the training part. Arms:
  read         answers of the model, then the rest of the first list (no training)
  base         first score, place in the first list, place in the answer
  words        base + closeness to the answers by file, class, package and text
  graph        words + closeness to the answers in the code graph
  mixed        graph, but the graph columns are permuted between methods of one file
  only         base + closeness in the code graph
Prefix flat-: neither the first list nor the text model knows the graph. Prefix turn-: both first lists, read in turn.
"""

import argparse
import csv
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

import train

PARAMS = train.PARAMS | dict(num_leaves=15, min_data_in_leaf=50, lambdarank_truncation_level=15)
FOLDS, ROUNDS, SEEDS, SAMPLE = 7, 250, 3, 150
ARMS = ("base", "words", "graph", "mixed", "only")


def names(columns, arm, kind):
    pre = "a_" if kind == "flat" else "b_"
    first = ["s_flat", "r_flat"] + (["s_full", "r_full"] if kind == "turn" else [])
    near = [c for c in columns if c.startswith(pre + "n_")] if arm in ("words", "graph", "mixed") else []
    graph = [c for c in columns if c.startswith(pre + "k_")] if arm in ("graph", "mixed", "only") else []
    return first + [pre + "llm"], near, graph


def matrix(t, arm, kind, seed):
    first, near, graph = names(list(t), arm, kind)
    out = [t[c] for c in first + near]
    if graph:
        perm = np.arange(len(t["method"]))
        if arm == "mixed":
            rng = np.random.default_rng(seed)
            free = np.flatnonzero(t[("a_" if kind == "flat" else "b_") + "llm"] > 90)
            order = free[np.argsort(t["file"][free], kind="stable")]
            perm[order] = order[np.lexsort((rng.random(len(order)), t["file"][order]))]
        out += [t[c][perm] for c in graph]
    return np.column_stack(out).astype(np.float32)


def untrained(t, kind):
    """The order the reader gets today: the answers of the model, then the rest of the first list."""
    r = t["r_flat"] if kind == "flat" else np.fmin(2 * t["r_full"] - 1, 2 * t["r_flat"])
    llm = t[("a_" if kind == "flat" else "b_") + "llm"]
    return -np.where(llm < 90, llm, 100 + np.nan_to_num(r, nan=1e6))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--fold", type=int, required=True)
    p.add_argument("--fit", type=int, nargs="+", default=[1, 2])
    p.add_argument("--test", type=int, nargs="+", default=[1, 2])
    p.add_argument("--save-top", type=int, default=60)
    a = p.parse_args()
    files = {f.stem.split("-", 1)[1]: f for f in sorted(a.data.rglob("feedback-*.parquet"))}
    out_of = sorted(files)[a.fold::FOLDS]
    cases = {"fit": [], "test": []}
    for name, f in files.items():
        t = pq.read_table(f)
        key = np.array(t.column("case").combine_chunks().dictionary_decode() if pa.types.is_dictionary(t.schema.field("case").type) else t.column("case"))
        col = {c: t.column(c).to_numpy() for c in t.column_names if c != "case"}
        cut = np.flatnonzero(np.concatenate([[True], key[1:] != key[:-1], [True]]))
        for i, j in zip(cut[:-1], cut[1:]):
            use = "test" if name in out_of else "fit"
            if int(col["part"][i]) in (a.test if use == "test" else a.fit):
                cases[use].append((name, key[i], {c: v[i:j] for c, v in col.items()}))
    rng = np.random.default_rng(0)
    fit = []
    for _, _, t in cases["fit"]:
        if t["hit"].any():
            neg = np.flatnonzero(~t["hit"])
            # answers of the model always stay: they are the hard negatives
            sure = neg[(t["a_llm"][neg] < 90) | (t["b_llm"][neg] < 90)]
            rest = np.setdiff1d(neg, sure)
            pick = np.sort(np.concatenate([np.flatnonzero(t["hit"]), sure, rng.choice(rest, min(SAMPLE, len(rest)), replace=False)]))
            fit.append((t, pick))
    group = [len(k) for _, k in fit]
    y = np.concatenate([t["hit"][k] for t, k in fit]).astype(np.int8)
    print("fit", len(fit), "test", len(cases["test"]), out_of, flush=True)
    models = {}
    for kind in ("flat", "turn"):
        for arm in ARMS:
            x = np.concatenate([matrix(t, arm, kind, i)[k] for i, (t, k) in enumerate(fit)])
            ds = lgb.Dataset(x, y, group=group, params=PARAMS).construct()
            models[f"{kind}-{arm}"] = [lgb.train(PARAMS | {"seed": s, "bagging_seed": s, "feature_fraction_seed": s, "num_threads": 4}, ds, ROUNDS) for s in range(SEEDS)]
    a.out.mkdir(parents=True, exist_ok=True)
    tops = []
    with (a.out / f"second-{a.fold}.csv").open("w", newline="") as h:
        w = csv.writer(h)
        w.writerow(["project", "case", "part", "distance", "variant", "rank", "known"])
        for i, (project, key, t) in enumerate(cases["test"]):
            scores = {f"{k}-read": untrained(t, k) for k in ("flat", "turn")}
            for v, ms in models.items():
                kind, arm = v.split("-")
                x = matrix(t, arm, kind, 10 ** 6 + i)
                scores[v] = sum(m.predict(x) for m in ms) / SEEDS
            for v, s in scores.items():
                w.writerow([project, key, int(t["part"][0]), float(t["distance"][0]), v, train.rank_of(s, t["hit"]), int((t["hit"] & ~np.isnan(t["s_flat"])).any())])
                tops += [(key, v, k + 1, int(t["method"][j])) for k, j in enumerate(np.argsort(-s, kind="stable")[:a.save_top])]
    pq.write_table(pa.table({n: list(c) for n, c in zip(("case", "variant", "place", "method"), zip(*tops))}), a.out / f"tops-{a.fold}.parquet", compression="zstd")


if __name__ == "__main__":
    main()
