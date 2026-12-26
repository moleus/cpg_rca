"""Train and apply the rankers.

python train.py --data DIR --train dev --test PROJECT|sealed --variants flat full ... --out OUT
fold0 to fold5: development and sealed repositories together, one sixth of them is the test part.
A project given in --test is removed from the training set, so each development fold is unseen.
Writes one CSV row per case and variant: the worst tied rank of the best placed true method (empty when absent).
"""

import argparse
import csv
import json
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

HERE = Path(__file__).parent
GROUPS = {
    "distance": ["g_down_stack", "g_up_stack", "g_down_top", "g_up_top", "g_down_log", "g_up_log", "g_up_throw", "g_any", "g_weak"],
    "walk": ["g_rwr_any", "g_rwr_down", "g_rwr_up", "g_rwr_stack", "g_rwr_log", "g_rwr_weak"],
    "data": ["g_data_out", "g_data_in", "g_rwr_data", "g_dep_data_field", "g_dep_cond_field", "g_dep_log_data_field", "g_dep_log_cond_field"],
    "lines": ["g_dep_line", "g_dep_data", "g_dep_cond", "g_dep_before", "g_dep_after", "g_dep_log_data", "g_dep_log_cond", "g_dep_deep"],
    "order": ["g_dep_" + a + b for a in ("", "up_") for b in ("sure", "maybe", "never", "later", "sure2", "maybe2")] + ["g_dep_up_path"],
    "degree": ["g_in", "g_out"],
    "narrow": ["g_callers_seen", "g_callees_seen", "g_narrow_down", "g_narrow_up"],
    "text": ["g_near_exc", "g_near_log"],
    "override": ["g_override"],
    "between": ["g_between"],
}
PARAMS = dict(objective="lambdarank", learning_rate=0.05, num_leaves=31, min_data_in_leaf=100, feature_fraction=0.5, bagging_fraction=0.8,
              bagging_freq=1, lambda_l2=5.0, lambdarank_truncation_level=20, label_gain=[0, 1], max_bin=127, verbose=-1, deterministic=True,
              force_row_wise=True)
ROUNDS, SEEDS, SAMPLE, MAX_TRUTH = 400, 3, 500, 10
QUEUE = ("v_queue", "v_level")                                                     # only flowqueue and turnqueue use them
NEARER = ("v_near", "v_forgotten", "v_place", "v_any") + QUEUE                    # in flowqueue a method cannot gain by being farther
RELATIVE = ("e_", "f_bm", "t_bm", "g_near", "f_past", "t_past", "f_hist_together", "g_rwr")


def projects(part):
    return list(json.loads((HERE / "projects.json").read_text())[part])


def panel():
    """Reports of the earlier graph atlas. They were already used to compare hand written rules, so the sealed set leaves them out."""
    return {k for v in json.loads((HERE / "projects.json").read_text())["atlas"].values() for k in v.get("only", ())}


def owner(path):
    """Project name from features-NAME-SHARD-WORKER.parquet or labels-NAME-SHARD-WORKER.jsonl."""
    return path.stem.split("-", 1)[1].rsplit("-", 2)[0]


def labels(data, names):
    out = {}
    for f in sorted(data.rglob("labels-*.jsonl")):
        if owner(f) in names:
            for line in f.open():
                r = json.loads(line)
                out[r["key"]] = r
    return out


def eligible(r):
    return 1 <= len(r["truth"]) <= MAX_TRUTH


def hard(r):
    return not any(t["observed"] for t in r["truth"])


def load(data, names, truth, sample=0, seed=0, beyond=False, pool=3):
    """Yield (project, case key, columns {name: array}, y). Rows found only through the prose of the report are dropped.

    beyond: the engineer has already read every observed method, so these rows are dropped too.
    """
    rng = np.random.default_rng(seed)
    seen = set()
    for f in sorted(data.rglob("features-*.parquet")):
        project = owner(f)
        if project not in names:
            continue
        try:
            pf = pq.ParquetFile(f)
        except pa.ArrowInvalid:
            print("skipped, the job was cancelled while writing:", f, flush=True)
            continue
        for g in range(pf.num_row_groups):
            t = pf.read_row_group(g)
            key = t.column("case")[0].as_py()
            r = truth.get(key)
            if r is None or not eligible(r) or key in seen:
                continue
            seen.add(key)
            method = t.column("method").to_numpy()
            y = np.isin(method, [m["method"] for m in r["truth"]])
            use = (t.column("pool").to_numpy() & pool) > 0
            if beyond:
                if not sample and not hard(r):
                    continue
                use &= ~t.column("observed").to_numpy()
            allowed = use
            stands = 1.0
            if sample:
                neg = np.flatnonzero(use & ~y)
                stands = max(1.0, len(neg) / sample)
                pick = neg if len(neg) <= sample else rng.choice(neg, sample, replace=False)
                use = np.zeros(len(y), bool)
                use[pick] = True
                use |= y & allowed
                if not (y & use).any():
                    continue
            rows = np.flatnonzero(use)
            cols = {c: t.column(c).to_numpy()[rows] for c in t.column_names if c not in ("case", "name")}
            cols["weight"] = np.where(y[rows], 1.0, stands)
            yield project, key, cols, y[rows]


def design(cols, names, shuffle, seed):
    """Matrix for one case. shuffle: None, 'all' or 'file' permutes the graph block between methods that were not observed; a tuple names the blocks to permute."""
    moved = shuffle if isinstance(shuffle, tuple) else ("g_",)
    n = len(cols["method"])
    perm = np.arange(n)
    if shuffle:
        rng = np.random.default_rng(seed)
        free = np.flatnonzero(~cols["observed"])
        if shuffle != "file":
            perm[free] = rng.permutation(free)
        else:
            order = free[np.argsort(cols["file"][free], kind="stable")]
            keys = cols["file"][order]
            mixed = order[np.lexsort((rng.random(len(order)), keys))]
            perm[order] = mixed
    out = []
    for c in names:
        if c == "g_in" or c == "g_out":
            x = cols[c]
        else:
            x = cols[c][perm] if c.startswith(moved) else cols[c]
        out.append(x)
        if c.startswith(RELATIVE):
            top = x.max() if n else 0
            out.append(x - top if c.startswith("g_rwr") else x / top if top > 0 else x)
    return np.column_stack(out).astype(np.float32)


def columns(variant, available):
    """Named sets, or blocks joined by a plus: f (text, stack, files), m (history of the method), e (links through earlier changes), g (code graph), t (prose).

    A capital letter permutes the block between the candidates of one bug.
    """
    if "+" in variant or variant.partition("-")[0] in ("f", "m", "e", "g", "t"):
        names, _, extra = variant.partition("-")
        parts = names.split("+")
        keep = tuple(x.lower() + "_" for x in parts) + ("c_",)
        moved = tuple(x.lower() + "_" for x in parts if x.isupper())
        return [c for c in available if c.startswith(keep) and c not in QUEUE and c not in GROUPS.get(extra, ())], moved or None
    f = [c for c in available if c.startswith(("f_", "c_"))]
    v = [c for c in available if c.startswith("v_") and c not in QUEUE]
    g = [c for c in available if c.startswith("g_")]
    t = [c for c in available if c.startswith("t_")]
    base, _, extra = variant.partition("-")
    shuffle = None
    if base in ("flat", "flattext"):
        cols = list(f)
    elif base in ("full", "fulltext"):
        cols = f + g
    elif base == "flow":
        cols = f + g + v
    elif base == "flowqueue":
        cols = f + g + v + list(QUEUE)
    elif base == "flatflow":
        cols = f + v
    elif base in ("shuffled", "shufflefile"):
        cols, shuffle = f + g, "all" if base == "shuffled" else "file"
    elif base == "degree":
        cols = f + GROUPS["degree"]
    elif base == "only":
        cols = f + GROUPS[extra]
        extra = ""
    elif base == "graph":
        cols = g + [c for c in f if c.startswith("c_")]
    else:
        raise ValueError(variant)
    if extra:
        cols = [c for c in cols if c not in GROUPS[extra]]
    if base.endswith("text"):
        cols += t
    return cols, shuffle


def rank_of(score, y):
    """Worst tied rank of the best placed true method."""
    if not y.any():
        return None
    return int((score >= score[y].max()).sum())


def softmax_loss(every):
    """Gradient of the softmax loss over the candidates of one bug. every: -sum of ln p over the true methods; otherwise -ln of their total p.

    The weight of a sampled false candidate says how many candidates it stands for.
    """
    def loss(pred, ds):
        size = np.asarray(ds.get_group(), np.int64)
        at = np.concatenate([[0], np.cumsum(size)[:-1]])
        share = lambda e: e / np.repeat(np.add.reduceat(e, at), size)
        y = ds.get_label() > 0
        e = np.exp(pred - np.repeat(np.maximum.reduceat(pred, at), size))
        p = share(e * ds.get_weight())
        if every:
            m = np.repeat(np.add.reduceat(y.astype(float), at), size)
            return m * p - y, np.maximum(m * p * (1 - p), 1e-6)
        z = np.where(y, pred, -np.inf)
        q = share(np.where(y, np.exp(z - np.repeat(np.maximum.reduceat(z, at), size)), 0))
        return p - q, np.maximum(p * (1 - p), 1e-6)
    return loss


def simple_orders(c):
    """Rankers without training."""
    pos = np.where(c["f_stack_pos"] < 99, 1000 - c["f_stack_pos"], 0) + np.where(c["f_log_score"] > 0, 100 + c["f_log_level"], 0)
    bm = c["f_bm_exc"] + c["f_bm_log"] + c["f_bm_frames"] + c["f_bmname_exc"] + c["f_bmname_log"] + c["f_bmname_frames"]
    file = c["f_bmfile_exc"] + c["f_bmfile_log"] + c["f_bmfile_frames"]
    near = np.where(c["f_line_gap"] < 9999, 1 / (1 + c["f_line_gap"]), 0)
    return {"stack": pos, "bm25": bm, "bm25file": file * 100 + bm, "stack+bm25": pos * 100 + bm, "stack+near": pos * 100 + near * 50 + bm / 100,
            "walk": c["g_rwr_any"], "walkdata": c["g_rwr_data"], "stack+walk": pos * 100 + c["g_rwr_any"]}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, required=True)
    p.add_argument("--test", required=True)
    p.add_argument("--variants", nargs="+", required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--rounds", type=int, default=ROUNDS)
    p.add_argument("--seeds", type=int, default=SEEDS)
    p.add_argument("--params", default="{}")
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--save-top", type=int, default=0)
    p.add_argument("--pool", type=int, default=3, help="bits of the candidate pool: 1 text and files, 2 code graph, 4 prose, 8 earlier changes")
    p.add_argument("--save-scores", action="store_true", help="store the score of every candidate of the test project")
    p.add_argument("--loss", choices=["lambda", "every", "any"], default="lambda", help="LambdaRank, or a softmax over the candidates of one bug")
    p.add_argument("--beyond", action="store_true", help="rank only methods that were not observed")
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    dev = projects("dev")
    test = projects(a.test) if a.test in ("sealed", "atlas") else projects("sealed") + projects("fresh") if a.test == "heldout" else [a.test]
    if a.test.startswith("fold"):
        dev = sorted(set(dev) | set(projects("sealed")))
        test = dev[int(a.test[4:])::6]
    train = [x for x in dev if x not in test]
    truth = labels(a.data, set(train) | set(test))
    fit = list(load(a.data, set(train), truth, sample=SAMPLE, beyond=a.beyond, pool=a.pool))
    group = np.array([len(y) for _, _, _, y in fit])
    y = np.concatenate([y for _, _, _, y in fit]).astype(np.int8)
    weight = None if a.loss == "lambda" else np.concatenate([c["weight"] for _, _, c, _ in fit])
    available = [c for c in fit[0][2] if c[:2] in ("f_", "g_", "t_", "c_", "m_", "e_", "v_")]
    missing = [k for k, r in truth.items() if r["project"] in train and eligible(r) and k not in {x[1] for x in fit}]
    print("train cases", len(fit), "rows", len(y), "reports without a candidate:", len(missing), flush=True)
    models = {}
    params = PARAMS | ({} if a.loss == "lambda" else {"objective": softmax_loss(a.loss == "every"), "lambda_l2": 1.0}) | json.loads(a.params) | {"num_threads": a.threads}
    for v in a.variants:
        if v == "simple":
            continue
        cols, shuffle = columns(v, available)
        x = np.concatenate([design(c, cols, shuffle, i) for i, (_, _, c, _) in enumerate(fit)])
        names = [n for c in cols for n in ([c, c + "~"] if c.startswith(RELATIVE) else [c])]
        own = params | ({"monotone_constraints": [-(n in NEARER) for n in names]} if v == "flowqueue" else {})
        ds = lgb.Dataset(x, y, group=group, weight=weight, params={k: q for k, q in own.items() if not callable(q)}, free_raw_data=True).construct()
        del x
        models[v] = (cols, shuffle, [lgb.train(own | {"seed": s, "bagging_seed": s, "feature_fraction_seed": s}, ds, a.rounds) for s in range(a.seeds)])
        gain = sum(m.feature_importance("gain") for m in models[v][2])
        with (a.out / f"gain-{a.test}-{v}.csv").open("w") as h:
            for n, g in sorted(zip(names, gain / gain.sum()), key=lambda z: -z[1]):
                h.write(f"{n},{g:.5f}\n")
        for i, m in enumerate(models[v][2]):
            m.save_model(a.out / f"model-{a.test}-{v}-{i}.txt")
        print("trained", v, len(cols), flush=True)
    with (a.out / f"ranks-{a.test}.csv").open("w", newline="") as h:
        w = csv.writer(h)
        w.writerow(["project", "case", "variant", "rank"])
        done = set()
        tops = (a.out / f"top-{a.test}.jsonl").open("w") if a.save_top else None
        kept = []
        for i, (project, key, c, yy) in enumerate(load(a.data, set(test), truth, beyond=a.beyond, pool=a.pool)):
            done.add(key)
            for name, s in simple_orders(c).items() if "simple" in a.variants else ():
                w.writerow([project, key, name, rank_of(s, yy)])
            scores = {}
            for v, (cols, shuffle, ms) in models.items():
                x = design(c, cols, shuffle, 10 ** 6 + i)
                s = sum(m.predict(x) for m in ms)
                scores[v] = pa.array((s / len(ms)).astype(np.float32))
                w.writerow([project, key, v, rank_of(s, yy)])
                if tops:
                    best = np.argsort(-s)[:a.save_top]
                    tops.write(json.dumps({"case": key, "variant": v, "top": [int(c["method"][j]) for j in best], "hit": [bool(yy[j]) for j in best]}) + "\n")
            place = lambda v: np.argsort(np.argsort(-scores[v].to_numpy(), kind="stable"), kind="stable")
            if "flat" in scores and "full" in scores and len(yy):
                w.writerow([project, key, "turn", rank_of(-np.minimum(2 * place("full"), 2 * place("flat") + 1), yy)])
            if "flat" in scores and "flow" in scores and len(yy):
                w.writerow([project, key, "turnflow", rank_of(-np.minimum(2 * place("flow"), 2 * place("flat") + 1), yy)])
                w.writerow([project, key, "near", rank_of(-c["v_any"], yy)])
            if "flow" in scores and "v_queue" in c and len(yy):
                order = np.searchsorted(np.sort(c["v_queue"]), c["v_queue"], side="right") - 1          # methods outside the slice share the last place
                w.writerow([project, key, "turnqueue", rank_of(-np.minimum(2 * place("flow"), 2 * order + 1), yy)])
            if a.save_scores and len(yy):
                kept.append(pa.table({"case": pa.array([key] * len(yy)).dictionary_encode(), "method": c["method"], "file": c["file"], "hit": yy, "calls": c["g_any"]} | scores))
        if kept:
            pq.write_table(pa.concat_tables(kept).unify_dictionaries(), a.out / f"scores-{a.test}.parquet", compression="zstd")
        for key, r in truth.items():
            if r["project"] in test and eligible(r) and key not in done and (hard(r) or not a.beyond):
                for v in list(models) + (list(["stack", "bm25"]) if "simple" in a.variants else []):
                    w.writerow([r["project"], key, v, None])


if __name__ == "__main__":
    main()
