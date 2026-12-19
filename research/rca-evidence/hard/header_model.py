"""Rebuild balanced retrieval and feature panels from independently bounded views."""

from common_h import HERE, TEMP, by, table, indexed, jsondata, read, write
from intake import VIEWS
from model import serialize, flags, positive, hitrank, MODELS
from bundle import DIRECT
from fast import score
import gzip, numpy as np, sys, json

CACHE = HERE / "header"
BASE = ["logs", "add_frames"]
V = BASE + ["add_headers", "add_jvm", "throw", "diag"]
TAIL = DIRECT[12:]
FEATURES = ["file", "byte"] + V + ["score_" + n for n in V] + TAIL
SETS = dict(header=BASE + ["add_headers", "add_jvm"], loose=BASE + ["throw", "diag"])


def pack(repo):
    CACHE.mkdir(exist_ok=True)
    records = []
    keys = []
    bounds = [0]
    with gzip.open(TEMP / (repo + ".intake.gz"), "rb") as f:
        for h in f:
            tag, k, n, *stuff = h.decode().split()
            total = int(stuff[-1])
            a = np.fromstring(
                b"".join(next(f) for _ in range(total)), dtype=np.int32, sep=" "
            ).reshape(total, 2 + 2 * len(VIEWS) + len(TAIL))
            ids = [VIEWS.index(z) for z in V]
            sub = np.column_stack(
                [
                    a[:, :2],
                    a[:, [2 + j for j in ids]],
                    a[:, [2 + len(VIEWS) + j for j in ids]],
                    a[:, -len(TAIL) :],
                ]
            )
            assert sub.shape[1] == len(FEATURES)
            r = sub[:, 2 : 2 + len(V)]
            r[r > 150] = 0
            valid = subset_mask(sub, "header") | subset_mask(sub, "loose")
            records.append(sub[valid])
            keys.append(k)
            bounds.append(bounds[-1] + int(valid.sum()))
    np.savez_compressed(
        CACHE / (repo + ".npz"), keys=keys, bounds=bounds, data=np.concatenate(records)
    )
    print(repo, len(keys), bounds[-1], flush=True)


def subset_mask(a, kind):
    cols = [
        FEATURES.index(q)
        for q in SETS[kind]
        + ["frame", "site", "from_stack", "to_stack", "from_site", "to_site"]
    ]
    return np.any(a[:, cols] > 0, axis=1)


def columns(kind, graph):
    v = SETS[kind]
    return v + ["score_" + q for q in v] + (TAIL if graph else TAIL[:7])


def load(repo, kind, truth):
    with np.load(CACHE / (repo + ".npz"), allow_pickle=False) as g:
        x = g["data"]
        keys = g["keys"].tolist()
        s = g["bounds"]
    for k, i, j in zip(keys, s, s[1:]):
        a = x[i:j]
        a = a[subset_mask(a, kind)]
        yield k, a, flags(a, positive(truth[k]))


def model(kind, graph):
    return kind + ("_calls" if graph else "_text")


def train(kind, answers):
    from sklearn.ensemble import HistGradientBoostingClassifier

    blocks = [
        (a, y) for repo in ("hive", "hadoop") for k, a, y in load(repo, kind, answers)
    ]
    x = np.concatenate([a for a, y in blocks])
    y = np.concatenate([y for a, y in blocks])
    del blocks
    for use in (False, True):
        cols = columns(kind, use)
        b = np.ascontiguousarray(
            x[:, [FEATURES.index(f) for f in cols]], dtype=np.float32
        )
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
            score(artifact, test) - 100,
            m.decision_function(test),
            atol=1.0e-8,
            rtol=0.0,
        )
        (MODELS / (model(kind, use) + ".json")).write_text(
            json.dumps(dict(columns=cols, model=artifact), separators=(",", ":")) + "\n"
        )
        print("fit", kind, use, len(y), int(y.sum()), flush=True)


def evaluate(answers):
    rows = {}
    base = indexed(read("intake.csv"))
    for repo in by(table("sample.csv"), "repo"):
        for kind in SETS:
            batch = list(load(repo, kind, answers))
            starts = np.cumsum([0] + [len(a) for k, a, y in batch])
            x = np.concatenate([a for k, a, y in batch])
            scores = {}
            for use in (False, True):
                name = model(kind, use)
                params = json.loads((MODELS / (name + ".json")).read_bytes())
                cols = columns(kind, use)
                assert params["columns"] == cols
                scores[name] = score(
                    params["model"], x[:, [FEATURES.index(f) for f in cols]]
                )
            for (k, a, y), lo, hi in zip(batch, starts, starts[1:]):
                r = rows.setdefault(k, dict(issue=k))
                r[kind + "_size"] = len(a)
                r[kind + "_covered"] = int(y.sum())
                for q in SETS[kind]:
                    ranks = a[y, FEATURES.index(q)]
                    rank = min((v for v in ranks if v > 0), default=0)
                    assert rank == (int(base[k][q]) if int(base[k][q]) <= 150 else 0)
                for name, v in scores.items():
                    r[name] = hitrank(v[lo:hi], y)
        print(repo, len(rows), flush=True)
    assert len(rows) == 3356
    write("header_ranks.csv", rows.values())


if __name__ == "__main__":
    if "--pack" in sys.argv:
        for repo in by(table("sample.csv"), "repo"):
            pack(repo)
    elif "--fit" in sys.argv:
        train(sys.argv[-1], indexed(jsondata("answers")))
    else:
        evaluate(indexed(jsondata("answers")))
