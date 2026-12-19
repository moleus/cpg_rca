"""Exploratory matched retraining on pre-specified path channel subsets."""

import sys
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from inference import save
from verify import read

channels = ("values", "receiver", "wide", "log", "calls", "backcall", "bothcall")
modes = ("shape", "full", "expression", "call_group", *channels, "file", "individual")


def select(x, cut, mode):
    assert x.shape[1] == cut + 51 and mode in modes
    if mode == "shape":
        return x[:, :cut]
    if mode == "full":
        return x
    body = x[:, cut + 2 :].reshape(len(x), 7, 7)
    if mode == "file":
        return np.column_stack((x[:, :cut], body[:, :, 3:6].reshape(len(x), -1)))
    if mode == "individual":
        return np.column_stack(
            (x[:, : cut + 2], body[:, :, [0, 1, 2, 6]].reshape(len(x), -1))
        )
    ids = (
        list(range(4))
        if mode == "expression"
        else list(range(4, 7))
        if mode == "call_group"
        else [channels.index(mode)]
    )
    subset = body[:, ids, :]
    exists = subset[:, :, 0] > 0
    reach = exists.sum(axis=1, dtype=np.int32)
    per_expression = exists[:, np.array(ids) < 4].sum(axis=1, dtype=np.int32)
    return np.column_stack(
        (x[:, :cut], reach, per_expression, subset.reshape(len(x), -1))
    ).astype(np.float32)


def fit(fr):
    data = fr.training("past") + fr.training("new")
    x, y, w = [np.concatenate([r[j] for r in data]) for j in (1, 2, 3)]
    (cut,) = {r[4] for r in data}
    models = {}
    for mode in modes:
        a = select(x, cut, mode)
        models[mode] = fr.HistGradientBoostingClassifier(
            max_iter=70,
            max_leaf_nodes=6,
            learning_rate=0.075,
            min_samples_leaf=40,
            l2_regularization=2,
            random_state=1701,
            early_stopping=False,
        ).fit(a, y, sample_weight=w)
        print(mode, len(data), a.shape, flush=True)
    return models, {r[0] for r in data}


def run(folder):
    from atlas import full_rank as fr

    meta = read(folder / "eligibility.csv")
    original = {r["issue"]: r for r in read(folder / "ninth-calibration.csv")}
    models, excluded = fit(fr)
    rows = []
    for i, (k, repo, path, build, base, gold) in enumerate(fr.ninth_inputs(meta)):
        assert repo not in excluded
        names, b, x, cut = fr.matrix(path, build, base)
        y = fr.targets(names, gold)
        pri = 1 / (10 + fr.worst(b))

        def rank(values, y=y):
            return int(np.sum(values >= values[y].max())) if y.any() else 0

        assert rank(b) == int(original[k]["initialized"])
        for mode, model in models.items():
            value = model.decision_function(select(x, cut, mode))
            fusion = pri + 1 / (10 + fr.worst(value))
            rows.append(
                {
                    "issue": k,
                    "repo": repo,
                    "mode": mode,
                    "features": int(model.n_features_in_),
                    "initialized": rank(b),
                    "learned": rank(value),
                    "fusion": rank(fusion),
                }
            )
            if mode in ("full", "shape"):
                a, z = (
                    ("graph", "fusion") if mode == "full" else ("shape", "shape_fusion")
                )
                assert (rank(value), rank(fusion)) == (
                    int(original[k][a]),
                    int(original[k][z]),
                ), (k, mode)
        if i % 25 == 0:
            print("predictions", i, k, flush=True)
    save(folder / "channel-ranks.csv", rows)
    summarize(folder)


def summarize(folder):
    original = {r["issue"]: r for r in read(folder / "ninth-calibration.csv")}
    meta = read(folder / "eligibility.csv")
    rows = read(folder / "channel-ranks.csv")
    table = {(r["issue"], r["mode"]): r for r in rows}
    assert len(rows) == len(table) == 215 * len(modes)
    summary = []
    changes = []
    for r in meta:
        k = r["issue"]
        for mode in modes:
            v = table[k, mode]
            assert (
                v["repo"] == r["repo"]
                and v["initialized"] == original[k]["initialized"]
            )
        for m, a, z in (
            ("shape", "shape", "shape_fusion"),
            ("full", "graph", "fusion"),
        ):
            assert (
                table[k, m]["learned"] == original[k][a]
                and table[k, m]["fusion"] == original[k][z]
            )
    for group in ("primary", "unique", "outside", "intake"):
        keys = [
            r["issue"]
            for r in meta
            if group == "intake"
            or (int(r[group]) and (group != "outside" or int(r["primary"])))
        ]
        for mode in modes:
            a = [table[k, mode] for k in keys]

            def hit(v):
                return 0 < int(v) <= 10

            records = [
                (hit(table[k, "shape"]["fusion"]), hit(table[k, mode]["fusion"]))
                for k in keys
            ]
            summary.append(
                {
                    "group": group,
                    "n": len(keys),
                    "mode": mode,
                    "features": a[0]["features"],
                    "learned": sum(hit(r["learned"]) for r in a),
                    "prior": sum(hit(r["initialized"]) for r in a),
                    "fused": sum(hit(r["fusion"]) for r in a),
                    "gain": records.count((False, True)),
                    "loss": records.count((True, False)),
                }
            )
            if group == "primary":
                for k, change in zip(keys, records, strict=True):
                    if change[0] != change[1]:
                        changes.append(
                            {
                                **table[k, mode],
                                "shape_fusion": table[k, "shape"]["fusion"],
                            }
                        )
    save(folder / "channel-summary.csv", summary)
    save(folder / "channel-changes.csv", changes)
    print("verified", len(rows), "predictions")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        summarize(Path("results/ninth"))
    else:
        assert len(sys.argv) == 3 and __debug__
        with threadpool_limits(limits=1):
            run(Path(sys.argv[2]))
