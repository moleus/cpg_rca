"""E14 Learned ranker: does it transfer across systems, and do graph features add anything?

Question
    A small supervised model ranks services by a probability of being the root cause, using only
    label-free evidence features. (1) Does a model trained on one system or one fault type work on another?
    (2) Do features from the pre-window call graph add accuracy beyond per-service anomaly scores?

Hypothesis
    Within one system a learned ranker can beat the plain metric score, but the evidence-to-cause
    relation differs between systems, so transfer across systems is weak. Graph features (the
    anomaly of callees and callers, "frontier" position) may help to break ties in the system where
    the call graph is deep (Train Ticket), and add little elsewhere.

Datasets (one job, the rest restored as extras): RE2-OB (main), RE2-TT, RE3-OB, RE3-TT.
Datasets that are missing in the store root are skipped and listed in result["skipped"].

Features per (case, service), all label-free, no service identity, fault window with the default windows
    metric kinds (cpu, mem, diskio, socket, error, latency-50, latency-90, workload): max robust z over the
        metrics of the kind; two values per kind: raw (log1p of z clipped at 1000) and rank-normalized
        (signals.rank_normalize over the candidates); 0 when absent. Also the overall metric max z.
    logs: template z, error-template z; traces: latency z, error z, count z (same two encodings; 0 when absent).
    graph (pre window trace graph, caller -> callee): in-degree and out-degree (distinct neighbours, divided
        by the number of graph nodes); mean and max rank-normalized metric anomaly of callees and of callers;
        is_frontier (no callee has a higher metric z); traffic share (share of pre-window traces that
        contain the service as a span service or as a named callee).
Models: logistic regression (standardized features, balanced class weight, C=1.0), and
    HistGradientBoostingClassifier (max_iter=100, otherwise default; random_state=0).
Feature sets: all, no_graph, graph_only (note: the neighbour features still use metric z of other
    services), metrics_only (metric features only).

Splits (the cases that are scored never enter the fit)
    S1 leave-one-system-out: train on TT (RE2+RE3) and test on OB RE2 and OB RE3 separately; train on
       OB (RE2+RE3) and test on TT RE2 and TT RE3 separately.
    S2 leave-one-fault-type-out inside RE2-OB and inside RE2-TT: for every fault type f of the dataset, train
       on the other fault types of the same dataset, test on f; the scores of all folds are pooled.
    S3 train on RE2 of a system, test on RE3 of the same system (resource faults -> code faults).
Controls
    all_permuted_labels: the "all" feature set trained with labels permuted among the services inside each
       training case (fixed seed). It must fall to chance (reported as chance_top1 = mean of 1/candidates).
References on the same test cases: metric_max_z, and signals.rrf over metric, log and trace latency.

Support / refutation
    Transfer is supported when the model beats metric_max_z and the rrf reference in the cross-system
    splits (S1) with the control at chance. Graph features add something when "all" beats "no_graph" in
    several splits by more than the noise of n cases (about 0.05 to 0.1 in Top-1 for n=30 to 90), and
    graph_only is above chance. If the control is not at chance, the pipeline leaks and the result is void.
"""
from __future__ import annotations

from functools import lru_cache
import math

import numpy as np
import pandas as pd

from research.lab import core, graphs, signals

META = {"id": "e14", "title": "Learned ranker: cross-system transfer and graph features",
        "datasets": ["RE2-OB"], "extra": ["RE2-TT", "RE3-OB", "RE3-TT"], "baseline": None}

DATASETS = ["RE2-OB", "RE2-TT", "RE3-OB", "RE3-TT"]
KINDS = ["cpu", "mem", "diskio", "socket", "error", "latency-50", "latency-90", "workload"]
CHANNELS = ["log", "log_err", "tlat", "terr", "tcount"]
CLIP = 1000.0
_template = lru_cache(maxsize=200000)(signals.template)

FEATURE_NAMES = ([f"mz_{k}" for k in KINDS] + ["mz_max"] + [f"mr_{k}" for k in KINDS] + ["mr_max"]
                 + [f"{c}_{e}" for c in CHANNELS for e in ("z", "r")]
                 + ["g_indeg", "g_outdeg", "g_callee_mean", "g_callee_max", "g_caller_mean", "g_caller_max",
                    "g_frontier", "g_share"])
FEATURE_SETS = {
    "all": FEATURE_NAMES,
    "no_graph": [n for n in FEATURE_NAMES if not n.startswith("g_")],
    "graph_only": [n for n in FEATURE_NAMES if n.startswith("g_")],
    "metrics_only": [n for n in FEATURE_NAMES if n.startswith(("mz_", "mr_"))],
}


# ------------------------------------------------------------------------------ feature extraction
def _squash(value) -> float:
    return float(np.log1p(min(max(float(value), 0.0), CLIP)))


def _log_channels(view):
    table = signals.log_counts(view, key=_template)
    if table.empty:
        return {}, {}
    z = np.abs(signals.poisson_z(table.c_pre.to_numpy(float), table.c_post.to_numpy(float),
                                 view.pre[1] - view.pre[0], view.post[1] - view.post[0]))
    table = table.assign(z=z)
    return (table.groupby("service")["z"].max().to_dict(),
            table.loc[table.error].groupby("service")["z"].max().to_dict())


def _trace_channels(view):
    """Latency, error and count scores in one pass; same formulas as signals.trace_scores."""
    spans = view.traces(view.pre[0], view.post[1])
    if spans.empty:
        return {}, {}, {}, spans
    pre, post = view.pre, view.post
    t = spans["t"].to_numpy(float)
    ld = np.log1p(spans["duration"].to_numpy(float))
    err = signals.is_error_status(spans["status"]).to_numpy()
    codes, names = pd.factorize(spans["service"])
    order = np.argsort(codes, kind="stable")
    cuts = np.flatnonzero(np.diff(codes[order])) + 1
    latency, error, count = {}, {}, {}
    for part in np.split(order, cuts):
        service = names[codes[part[0]]]
        in_pre, in_post = t[part] < pre[1], t[part] >= post[0]
        n_a, n_b = int(in_pre.sum()), int(in_post.sum())
        count[service] = abs(float(signals.poisson_z(n_a, n_b, pre[1] - pre[0], post[1] - post[0])))
        if n_a < 5 or n_b < 5:
            continue
        flag = err[part]
        p0, p1 = flag[in_pre].mean(), flag[in_post].mean()
        pooled = (p0 * n_a + p1 * n_b) / (n_a + n_b)
        error[service] = float(abs(p1 - p0) / math.sqrt(max(pooled * (1 - pooled), 1e-4) * (1 / n_a + 1 / n_b)))
        x, y = ld[part][in_pre], ld[part][in_post]
        x, y = x[np.isfinite(x)], y[np.isfinite(y)]
        if len(x) >= 5 and len(y) >= 5:
            latency[service] = float(abs(np.median(y) - np.median(x)) / max(signals.robust_sigma(x), 0.05))
    return latency, error, count, spans


def _graph_columns(view, spans, metric_max: dict) -> dict:
    """Graph features per candidate from the pre-window spans."""
    candidates = view.candidates
    keep = set(candidates)
    pre_spans = spans.loc[spans.t < view.pre[1]] if not spans.empty else spans
    edges = graphs.trace_edges(pre_spans, keep)
    graph: dict = {}
    if not edges.empty:
        for (a, b), w in edges.groupby(["caller", "callee"]).size().items():
            if a in keep and b in keep:
                graph.setdefault(a, {})[b] = int(w)
    reverse = graphs.reverse(graph)
    nodes = max(len(graphs.nodes_of(graph)), 1)
    rank = signals.rank_normalize(metric_max, candidates)
    share = {}
    if not pre_spans.empty:
        pairs = [pre_spans[["service", "traceID"]].set_axis(["s", "traceID"], axis=1)]
        if not edges.empty:
            pairs.append(edges[["callee", "traceID"]].set_axis(["s", "traceID"], axis=1))
        pairs = pd.concat(pairs).drop_duplicates()
        total = max(pre_spans["traceID"].nunique(), 1)
        share = (pairs.groupby("s").size() / total).to_dict()
    out = {}
    for s in candidates:
        callees, callers = list(graph.get(s, {})), list(reverse.get(s, {}))
        own = metric_max.get(s, 0.0)
        out[s] = {
            "g_indeg": len(callers) / nodes, "g_outdeg": len(callees) / nodes,
            "g_callee_mean": float(np.mean([rank[c] for c in callees])) if callees else 0.0,
            "g_callee_max": float(max(rank[c] for c in callees)) if callees else 0.0,
            "g_caller_mean": float(np.mean([rank[c] for c in callers])) if callers else 0.0,
            "g_caller_max": float(max(rank[c] for c in callers)) if callers else 0.0,
            "g_frontier": 0.0 if any(metric_max.get(c, 0.0) > own for c in callees) else 1.0,
            "g_share": float(min(share.get(s, 0.0), 1.0)),
        }
    return out


def case_features(view):
    """Label-free feature rows (dict service -> feature dict) and raw channel scores of one case."""
    table = signals.metric_table(view).dropna(subset=["z"])
    by_kind = {k: table.loc[table.kind == k].groupby("service")["z"].max().to_dict() for k in KINDS}
    metric_max = table.groupby("service")["z"].max().to_dict()
    channels = {"metric_max": metric_max, "log": {}, "log_err": {}, "tlat": {}, "terr": {}, "tcount": {}}
    spans = pd.DataFrame()
    if view.has_logs:
        channels["log"], channels["log_err"] = _log_channels(view)
    if view.has_traces:
        channels["tlat"], channels["terr"], channels["tcount"], spans = _trace_channels(view)
    graph = (_graph_columns(view, spans, metric_max) if view.has_traces
             else {s: {n: 0.0 for n in FEATURE_NAMES if n.startswith("g_")} for s in view.candidates})
    ranks = {k: signals.rank_normalize(by_kind[k], view.candidates) for k in KINDS}
    ranks["max"] = signals.rank_normalize(metric_max, view.candidates)
    chan_rank = {c: signals.rank_normalize(channels[c], view.candidates) for c in CHANNELS}
    rows = {}
    for s in view.candidates:
        row = {}
        for k in KINDS:
            row[f"mz_{k}"] = _squash(by_kind[k].get(s, 0.0))
            row[f"mr_{k}"] = ranks[k][s]
        row["mz_max"], row["mr_max"] = _squash(metric_max.get(s, 0.0)), ranks["max"][s]
        for c in CHANNELS:
            row[f"{c}_z"] = _squash(channels[c].get(s, 0.0))
            row[f"{c}_r"] = chan_rank[c][s]
        row.update(graph[s])
        rows[s] = row
    refs = {"metric": metric_max, "log": channels["log"], "tlat": channels["tlat"]}
    return rows, refs


def build_dataset(ctx, name, notes):
    """Return (rows list, cases dict) for one dataset, or None when it is not in the store root."""
    root = ctx.store.parent / name
    if not (root / "index.json").exists():
        notes["skipped"].append(name)
        return None
    index, views = core.open_dataset(ctx, name)
    truth = core.load_truth(ctx, name)
    rows, cases = [], {}
    for view in views():
        feats, refs = case_features(view)
        key = f"{name}|{view.cid}"
        cases[key] = {"dataset": name, "cid": view.cid, "candidates": list(view.candidates),
                      "truth": truth[view.cid]["service"], "fault": truth[view.cid]["fault"], "refs": refs}
        for s in view.candidates:
            rows.append({"key": key, "service": s, "y": int(s == truth[view.cid]["service"]), **feats[s]})
        view.release()
    return rows, cases


# ------------------------------------------------------------------------------ splits and models
def _make_model(kind, seed):
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    if kind == "logreg":
        return make_pipeline(StandardScaler(), LogisticRegression(C=1.0, class_weight="balanced", max_iter=2000))
    return HistGradientBoostingClassifier(max_iter=100, random_state=seed)


def define_folds(cases: dict, notes: dict):
    """List of (train case keys, {split name: test case keys}). Cases that are scored never enter the fit."""
    by = {}
    for key, c in cases.items():
        by.setdefault(c["dataset"], []).append(key)
    keys = lambda *names: [k for n in names for k in by.get(n, [])]  # noqa: E731
    folds = []
    for src, dst, tag in (("TT", "OB", "S1_train_TT"), ("OB", "TT", "S1_train_OB")):
        tests = {f"{tag}_test_RE{r}-{dst}": keys(f"RE{r}-{dst}") for r in (2, 3)}
        folds.append((keys(f"RE2-{src}", f"RE3-{src}"), tests))
    for system in ("OB", "TT"):
        name = f"RE2-{system}"
        for fault in sorted({cases[k]["fault"] for k in keys(name)}):
            test = [k for k in keys(name) if cases[k]["fault"] == fault]
            train = [k for k in keys(name) if cases[k]["fault"] != fault]
            folds.append((train, {f"S2_leave_one_fault_out_{name}": test}))
    for system in ("OB", "TT"):
        folds.append((keys(f"RE2-{system}"), {f"S3_train_RE2-{system}_test_RE3-{system}": keys(f"RE3-{system}")}))
    return [f for f in folds if f[0] and any(f[1].values())]


def run_splits(frame: pd.DataFrame, cases: dict, seed: int = 20261211, models=("logreg", "hgb"), notes=None):
    notes = notes if notes is not None else {"skipped": []}
    X = frame[FEATURE_NAMES].to_numpy(float)
    y = frame["y"].to_numpy(int)
    services = frame["service"].to_numpy()
    rows_of = {k: np.array(v) for k, v in frame.groupby("key").indices.items()}
    col = {n: i for i, n in enumerate(FEATURE_NAMES)}
    results: dict = {}
    coefs: dict = {}
    for fold_id, (train_keys, tests) in enumerate(define_folds(cases, notes)):
        train_rows = np.concatenate([rows_of[k] for k in train_keys])
        y_train = y[train_rows]
        if y_train.sum() == 0:
            continue
        rng = np.random.default_rng(seed + fold_id)
        y_perm = np.concatenate([rng.permutation(y[rows_of[k]]) for k in train_keys])
        for kind in models:
            plan = [(fs, cols, y_train) for fs, cols in FEATURE_SETS.items()]
            plan.append(("all_permuted_labels", FEATURE_SETS["all"], y_perm))
            for fs, cols, labels in plan:
                idx = [col[n] for n in cols]
                model = _make_model(kind, seed).fit(X[train_rows][:, idx], labels)
                if kind == "logreg" and fs == "all":
                    for split in tests:
                        coefs.setdefault(split, []).append(model[-1].coef_[0])
                for split, test_keys in tests.items():
                    if not test_keys:
                        continue
                    bucket = results.setdefault(split, {}).setdefault(fs, {}).setdefault(kind, [])
                    for k in test_keys:
                        rows = rows_of[k]
                        proba = model.predict_proba(X[rows][:, idx])[:, 1]
                        o = core.outcome(dict(zip(services[rows], proba)), cases[k]["candidates"], cases[k]["truth"])
                        bucket.append((o["top1"], o["top3"], o["rr"]))
    splits = {s: {fs: {m: _agg(v) for m, v in per.items()} for fs, per in by_fs.items()}
              for s, by_fs in results.items()}
    top = {}
    for split, items in coefs.items():
        mean = np.mean(items, axis=0)
        order = np.argsort(-np.abs(mean))[:8]
        top[split] = [[FEATURE_NAMES[i], round(float(mean[i]), 3)] for i in order]
    return splits, top, test_keys_of(define_folds(cases, notes))


def test_keys_of(folds):
    out = {}
    for _, tests in folds:
        for split, keys in tests.items():
            out.setdefault(split, []).extend(keys)
    return out


def _agg(values):
    arr = np.array(values, dtype=float)
    return {"top1": round(float(arr[:, 0].mean()), 4), "top3": round(float(arr[:, 1].mean()), 4),
            "mrr": round(float(arr[:, 2].mean()), 4), "n": int(len(arr))}


def references(cases: dict, test_keys: dict):
    out = {}
    for split, keys in test_keys.items():
        if not keys:
            continue
        metric, fused, chance = [], [], []
        for k in keys:
            c = cases[k]
            m = core.outcome(c["refs"]["metric"], c["candidates"], c["truth"])
            f = core.outcome(signals.rrf([c["refs"]["metric"], c["refs"]["log"], c["refs"]["tlat"]], c["candidates"]),
                             c["candidates"], c["truth"])
            metric.append((m["top1"], m["top3"], m["rr"]))
            fused.append((f["top1"], f["top3"], f["rr"]))
            chance.append(1.0 / len(c["candidates"]))
        out[split] = {"metric_max_z": _agg(metric), "rrf_metric_log_tlat": _agg(fused),
                      "chance_top1": round(float(np.mean(chance)), 4)}
    return out


def custom(ctx):
    notes = {"skipped": []}
    rows, cases = [], {}
    for name in DATASETS:
        built = build_dataset(ctx, name, notes)
        if built:
            rows += built[0]
            cases.update(built[1])
    result = {"definition": __doc__.split("Splits")[1].split("Controls")[0].strip(),
              "seed": ctx.seed, "skipped": notes["skipped"], "datasets_used": sorted({c["dataset"] for c in cases.values()}),
              "n_cases": {d: sum(1 for c in cases.values() if c["dataset"] == d) for d in DATASETS}}
    if not rows:
        result["note"] = "no dataset available"
        return result
    frame = pd.DataFrame(rows)
    splits, top, test_keys = run_splits(frame, cases, ctx.seed)
    result.update({"splits": splits, "references": references(cases, test_keys), "top_coefficients": top,
                   "feature_sets": {k: len(v) for k, v in FEATURE_SETS.items()}})
    if not splits:
        result["note"] = "no split could be formed from the datasets present"
    return result


# ------------------------------------------------------------------------------ synthetic unit check
def _synthetic(seed=0, n_cases=24):
    rng = np.random.default_rng(seed)
    rows, cases = [], {}
    for dataset, n_cand in (("RE2-OB", 6), ("RE3-OB", 6), ("RE2-TT", 15), ("RE3-TT", 15)):
        for i in range(n_cases):
            cands = [f"s{j}" for j in range(n_cand)]
            truth = cands[int(rng.integers(n_cand))]
            key = f"{dataset}|c{i}"
            metric = {}
            for s in cands:
                row = {n: float(rng.random()) for n in FEATURE_NAMES}
                if s == truth:
                    row["mr_cpu"] = 3.0 + rng.random()  # planted signal in one feature
                metric[s] = row["mr_cpu"]
                rows.append({"key": key, "service": s, "y": int(s == truth), **row})
            cases[key] = {"dataset": dataset, "cid": f"c{i}", "candidates": cands, "truth": truth,
                          "fault": ["cpu", "mem", "disk"][i % 3], "refs": {"metric": metric, "log": {}, "tlat": {}}}
    return pd.DataFrame(rows), cases


if __name__ == "__main__":
    frame, cases = _synthetic()
    splits, top, tests = run_splits(frame, cases)
    refs = references(cases, tests)
    for split, per in sorted(splits.items()):
        all_lr, ctrl = per["all"]["logreg"], per["all_permuted_labels"]["logreg"]
        print(f"{split:42s} all/logreg top1={all_lr['top1']:.2f} n={all_lr['n']} "
              f"control={ctrl['top1']:.2f} chance={refs[split]['chance_top1']:.2f} ref={refs[split]['metric_max_z']['top1']:.2f}")
        assert all_lr["top1"] > 0.8, split
        assert ctrl["top1"] < all_lr["top1"] - 0.3, split
    assert any(c.startswith("S1") for c in splits) and any(c.startswith("S2") for c in splits) \
        and any(c.startswith("S3") for c in splits)
    # no case is scored by a model that was fitted on it
    for train, tests_in in define_folds(cases, {"skipped": []}):
        assert not set(train) & {k for v in tests_in.values() for k in v}
    print("synthetic check ok; top coefficients:", next(iter(top.values()))[:2])
