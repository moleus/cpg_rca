"""Second ranking after the language model has answered. python second.py --data DIR --out OUT --fold N [--fit 1 2 --test 1 2]

The project of a test bug is never in the training part. Arms:
  read         answers of the model, then the rest of the first list (no training)
  base         first score, place in the first list, place in the answer
  words        base + closeness to the answers by file, class, package and text
  graph        words + closeness to the answers in the code graph
  mixed        graph, but the graph columns are permuted between methods of one file
  only         base + closeness in the code graph
--unread: rank only the methods that the model has not read, trained on them alone. Extra arms: start = words + the first list that knows the graph,
all = start + closeness in the code graph.
Prefix flat-: neither the first list nor the text model knows the graph. Prefix turn-: both first lists, read in turn.
"""

import argparse
import csv
import json
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

import train

PARAMS = train.PARAMS | dict(num_leaves=15, min_data_in_leaf=50, lambdarank_truncation_level=15)
FOLDS, ROUNDS, SEEDS, SAMPLE = 7, 250, 3, 150
ARMS = ("base", "words", "graph", "mixed", "only")
UNREAD = ("base", "words", "start", "graph", "all", "mixed", "mixall")
READ, NEW = 30, 30


def names(columns, arm, kind):
    pre = "a_" if kind == "flat" else "b_"
    first = ["s_flat", "r_flat"] + (["s_full", "r_full"] if kind == "turn" or arm in ("start", "all", "mixall") else [])
    near = [c for c in columns if c.startswith(pre + "n_")] if arm in ("words", "graph", "mixed", "start", "all", "mixall") else []
    graph = [c for c in columns if c.startswith(pre + "k_")] if arm in ("graph", "mixed", "only", "all", "mixall") else []
    return first + [pre + "llm"], near, graph


def matrix(t, arm, kind, seed):
    first, near, graph = names(list(t), arm, kind)
    out = [t[c] for c in first + near]
    if graph:
        perm = np.arange(len(t["method"]))
        if arm.startswith("mix"):
            rng = np.random.default_rng(seed)
            free = np.flatnonzero(t[("a_" if kind == "flat" else "b_") + "llm"] > 90)
            order = free[np.argsort(t["file"][free], kind="stable")]
            perm[order] = order[np.lexsort((rng.random(len(order)), t["file"][order]))]
        out += [t[c][perm] for c in graph]
    return np.column_stack(out).astype(np.float32)


def first_list(t, kind):
    r = t["r_flat"] if kind == "flat" else np.fmin(2 * t["r_full"] - 1, 2 * t["r_flat"])
    return -np.nan_to_num(r, nan=1e6)


def untrained(t, kind):
    """The order the reader gets today: the answers of the model, then the rest of the first list."""
    r = -first_list(t, kind)
    llm = t[("a_" if kind == "flat" else "b_") + "llm"]
    return -np.where(llm < 90, llm, 100 + r)


def unread(t, kind):
    """The case without the candidates that the model has read."""
    first = np.argsort(-first_list(t, kind), kind="stable")[:READ]
    keep = np.ones(len(t["method"]), bool)
    keep[first] = False
    return {c: v[keep] for c, v in t.items()}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--fold", type=int, required=True)
    p.add_argument("--fit", type=int, nargs="+", default=[1, 2])
    p.add_argument("--test", type=int, nargs="+", default=[1, 2])
    p.add_argument("--save-top", type=int, default=60)
    p.add_argument("--unread", action="store_true")
    p.add_argument("--fresh", nargs="?", const="fresh", help="test on this set of repositories (names joined by commas), fit on all others")
    p.add_argument("--params", default="{}", help="JSON, changes to the parameters of LightGBM")
    p.add_argument("--rounds", type=int, default=ROUNDS)
    p.add_argument("--sample", type=int, default=SAMPLE)
    p.add_argument("--first-seed", type=int, default=0)
    a = p.parse_args()
    files = {f.stem.split("-", 1)[1]: f for f in sorted(a.data.rglob("feedback-*.parquet"))}
    out_of = sorted(set(files) & {x for s in a.fresh.split(',') for x in train.projects(s)}) if a.fresh else sorted(files)[a.fold::FOLDS]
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
    print("fit", len(cases["fit"]), "test", len(cases["test"]), out_of, flush=True)
    models = {}
    for kind in ("flat", "turn"):
        rng = np.random.default_rng(0)
        fit = []
        for _, _, t in cases["fit"]:
            t = unread(t, kind) if a.unread else t
            if t["hit"].any():
                neg = np.flatnonzero(~t["hit"])
                # answers of the model always stay: they are the hard negatives
                sure = neg[t[("a_" if kind == "flat" else "b_") + "llm"][neg] < 90]
                rest = np.setdiff1d(neg, sure)
                fit.append((t, np.sort(np.concatenate([np.flatnonzero(t["hit"]), sure, rng.choice(rest, min(a.sample, len(rest)), replace=False)]))))
        y = np.concatenate([t["hit"][k] for t, k in fit]).astype(np.int8)
        params = PARAMS | ({"lambdarank_truncation_level": NEW} if a.unread else {}) | json.loads(a.params)
        print(kind, "bugs with a cause to learn from", len(fit), flush=True)
        for arm in UNREAD if a.unread else ARMS:
            x = np.concatenate([matrix(t, arm, kind, i)[k] for i, (t, k) in enumerate(fit)])
            ds = lgb.Dataset(x, y, group=[len(k) for _, k in fit], params=params).construct()
            models[f"{kind}-{arm}"] = [lgb.train(params | {"seed": s, "bagging_seed": s, "feature_fraction_seed": s, "num_threads": 4}, ds, a.rounds) for s in range(a.first_seed, a.first_seed + SEEDS)]
    a.out.mkdir(parents=True, exist_ok=True)
    tops = []
    with (a.out / f"second-{a.fold}.csv").open("w", newline="") as h:
        w = csv.writer(h)
        w.writerow(["project", "case", "part", "distance", "variant", "rank", "known"])
        for i, (project, key, t) in enumerate(cases["test"]):
            whole = t
            scores = {f"{k}-read": untrained(t, k) for k in ("flat", "turn")}
            for v, ms in models.items():
                kind, arm = v.split("-")
                t = unread(whole, kind) if a.unread else whole
                x = matrix(t, arm, kind, 10 ** 6 + i)
                scores[v] = sum(m.predict(x) for m in ms) / SEEDS
            for v, s in scores.items():
                t = unread(whole, v.split("-")[0]) if a.unread and not v.endswith("-read") else whole
                w.writerow([project, key, int(t["part"][0]), float(t["distance"][0]), v, train.rank_of(s, t["hit"]), int((t["hit"] & ~np.isnan(t["s_flat"])).any())])
                tops += [(key, v, k + 1, int(t["method"][j])) for k, j in enumerate(np.argsort(-s, kind="stable")[:a.save_top])]
    if a.unread:
        lists = {}
        for key, v, _, m in tops:
            lists.setdefault((key, v), []).append(m)
        order = lambda t, c: [int(m) for m in t["method"][np.argsort(t[c], kind="stable")][:int((t[c] < 90).sum())]]
        answers = {(key, kind): order(t, c) for _, key, t in cases["test"] for kind, c in (("flat", "a_llm"), ("turn", "b_llm"))}
        with (a.out / f"top-again-{a.fold}.jsonl").open("w") as h:
            for (key, v), ms in lists.items():
                if v in ("flat-words", "flat-all", "turn-all"):
                    h.write(json.dumps({"case": key, "variant": v, "top": answers[key, v.split("-")[0]][:10] + ms[:NEW]}) + "\n")
    pq.write_table(pa.table({n: list(c) for n, c in zip(("case", "variant", "place", "method"), zip(*tops))}), a.out / f"tops-{a.fold}.parquet", compression="zstd")


if __name__ == "__main__":
    main()
