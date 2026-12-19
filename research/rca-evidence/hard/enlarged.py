"""Re-rank a common expanded set. Only development targets are used in fit."""

from common_h import table, read, write, jsondata, indexed, by, TEMP, HERE
from bundle import parts, COL, FEATURES
from model import (
    LOCATION,
    CALLS,
    SOURCES,
    MODELS,
    positive,
    flags,
    serialize,
    marked,
    hitrank,
)
from fast import score
from wide import parse
import numpy as np
import json, sys

WIDE = HERE / "expanded"
EXTRA = ["bm_w", "file_w", "forward_w", "reverse_w", "both_w", "permuted_w"]
PANELS = {
    "lex_w": LOCATION + EXTRA[:2],
    "sham_w": LOCATION + EXTRA[:2] + EXTRA[-1:],
    "local_w": LOCATION + CALLS + SOURCES + EXTRA[:2],
    "graph_w": LOCATION + CALLS + SOURCES + EXTRA[:5],
}
features = FEATURES + EXTRA


def ids(a):
    return a[:, 0].astype(np.int64) * 2**32 + a[:, 1]


def compress(repo):
    WIDE.mkdir(exist_ok=True)
    records = []
    appended = []
    keys = []
    base = [0]
    adds = [0]
    for (k, x), (key, n, a) in zip(
        parts(repo), parse(TEMP / (repo + ".wide.gz")), strict=True
    ):
        assert k == key
        wide = a[:, 2::2]
        include = np.any(
            (wide[:, [0, 1, 4]] > 0) & (wide[:, [0, 1, 4]] <= 1000), axis=1
        )
        original = ids(x)
        expansion = ids(a)
        both, small, big = np.intersect1d(
            original, expansion, assume_unique=True, return_indices=True
        )
        include[big] = False
        new = a[include, :2]
        extra = np.zeros((len(original) + len(new), 6), np.uint16)
        extra[small] = wide[big]
        extra[len(original) :] = wide[include]
        seen = x[:, COL["diag"]] > 0
        assert np.array_equal(extra[: len(x), 0][seen], x[seen, COL["diag"]])
        records.append(extra)
        appended.append(new)
        keys.append(k)
        base.append(base[-1] + len(extra))
        adds.append(adds[-1] + len(new))
    np.savez_compressed(
        WIDE / (repo + ".npz"),
        keys=keys,
        bounds=base,
        offsets=adds,
        values=np.concatenate(records),
        new=np.concatenate(appended),
    )
    print("add", repo, base[-1], adds[-1], flush=True)


def merge(repo):
    with np.load(WIDE / (repo + ".npz"), allow_pickle=False) as g:
        values = g["values"]
        new = g["new"]
        keys = g["keys"].tolist()
        base = g["bounds"]
        adds = g["offsets"]
    for i, (k, x) in enumerate(parts(repo)):
        assert keys[i] == k
        b = values[base[i] : base[i + 1]]
        z = new[adds[i] : adds[i + 1]]
        a = np.zeros((len(b), len(features)), dtype=np.int32)
        a[: len(x), : len(FEATURES)] = x
        a[len(x) :, :2] = z
        a[:, len(FEATURES) :] = b
        # The missing method scores in the older retrieval remain zero. Recover same-file flags from that pool.
        for tag in ["file_log", "file_diag", "stack_file", "site_file"]:
            j = COL[tag]
            if len(x):
                lookup = np.zeros(max(a[:, 0]) + 1, dtype=np.int32)
                np.maximum.at(lookup, x[:, 0], x[:, j])
                a[len(x) :, j] = lookup[z[:, 0]]
        yield k, a, len(x)


def subset(x, panel):
    return np.ascontiguousarray(
        x[:, [features.index(k) for k in panel]], dtype=np.float32
    )


def fit(answers):
    from sklearn.ensemble import HistGradientBoostingClassifier

    blocks = []
    ys = []
    for repo in ["hive", "hadoop"]:
        for k, a, n in merge(repo):
            blocks.append(a)
            ys.append(flags(a, positive(answers[k])))
    x = np.concatenate(blocks)
    y = np.concatenate(ys)
    del blocks
    for name, p in PANELS.items():
        b = subset(x, p)
        m = HistGradientBoostingClassifier(
            learning_rate=0.09,
            max_iter=55,
            max_depth=5,
            max_leaf_nodes=15,
            min_samples_leaf=55,
            l2_regularization=1.0,
            early_stopping=False,
            random_state=20261219,
        )
        m.fit(b, y, sample_weight=np.where(y, 60.0, 1.0))
        artifact = serialize(m)
        test = b[::151]
        assert np.allclose(
            score(artifact, test) - 100, m.decision_function(test), atol=1e-8, rtol=0.0
        )
        (MODELS / (name + ".json")).write_text(
            json.dumps(dict(columns=p, model=artifact), separators=(",", ":")) + "\n"
        )
        print("fit", name, len(y), int(y.sum()), flush=True)


def evaluate(answers):
    labels = indexed(read("ledger.csv"))
    rows = []
    for repo in by(table("sample.csv"), "repo"):
        data = list(merge(repo))
        base = np.cumsum([0] + [len(a) for k, a, n in data])
        x = np.concatenate([a for k, a, n in data])
        scores = {}
        for name, p in PANELS.items():
            obj = json.loads((MODELS / (name + ".json")).read_bytes())
            assert obj["columns"] == p
            scores[name] = score(obj["model"], subset(x, p))
        del x
        for (k, a, n), i, j in zip(data, base, base[1:]):
            sel = flags(a, positive(answers[k]))
            w = a[:, len(FEATURES) :]
            assert int(sel[:n].sum()) == int(labels[k]["covered"])
            blocked = marked(a)
            both = (w[:, 4] > 0) & (w[:, 4] <= 1000)
            fm = (w[:, 1] > 0) & (w[:, 1] <= 1000)
            bm = (w[:, 0] > 0) & (w[:, 0] <= 1000)
            direct = fm | bm
            direct[:n] = True
            assert np.all(direct | both)
            r = dict(
                issue=k,
                repo=repo,
                split=labels[k]["split"],
                pool=len(a),
                covered=int(sel.sum()),
                base_text_size=int(direct.sum()),
                base_text_covered=int(np.sum(sel & direct)),
            )
            for name, v in scores.items():
                s = v[i:j]
                r[name] = hitrank(s, sel)
                r[name + "_mask"] = hitrank(np.where(blocked, 0, s), sel)
                r[name + "_narrow"] = hitrank(s[:n], sel[:n])
                r[name + "_no_expansion"] = hitrank(np.where(direct, s, 0), sel)
            rows.append(r)
        print("evaluate", repo, len(rows), flush=True)
    assert len(rows) == 3356
    write("expanded.csv", rows)


if __name__ == "__main__":
    if "--pack" in sys.argv:
        for repo in sys.argv[sys.argv.index("--pack") + 1 :] or by(
            table("sample.csv"), "repo"
        ):
            compress(repo)
    else:
        ans = indexed(jsondata("answers"))
        if "--fit" in sys.argv:
            fit(ans)
        evaluate(ans)
