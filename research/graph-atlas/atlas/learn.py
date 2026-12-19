import gzip, json, sys
from pathlib import Path
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import KFold
from threadpoolctl import threadpool_limits
from .archive import write
from .data import root


def load(repo):
    groups = []
    for line in Path("results/" + repo + ".jsonl").read_text().splitlines():
        obj = json.loads(line)
        gold = set(map(tuple, obj["gold"]))
        with gzip.open(root / "vectors" / (obj["issue"] + ".gz")) as f:
            vectors = json.load(f)
        keys, x = zip(*vectors)
        assert len(x[0]) == 32
        groups.append(
            (
                obj["issue"],
                keys,
                np.asarray(x),
                np.asarray([tuple(k) in gold for k in keys]),
            )
        )
    return groups


def train_models(train):
    x = np.concatenate([g[2] for g in train])
    y = np.concatenate([g[3] for g in train])
    models = {}
    for name, drop in [("plain", [11, 12, 13, 14, 29, 31]), ("learned", [])]:
        cols = [i for i in range(32) if i not in drop]
        model = HistGradientBoostingClassifier(
            max_iter=65,
            max_leaf_nodes=7,
            min_samples_leaf=40,
            learning_rate=0.07,
            l2_regularization=1,
            early_stopping=False,
            random_state=51,
        )
        model.fit(x[:, cols], y)
        models[name] = (model, cols)
    return models


def score(models, z):
    scores = {
        name: model.decision_function(z[:, cols])
        for name, (model, cols) in models.items()
    }
    scores["blend"] = 0.5 * (scores["plain"] + scores["learned"])
    return scores


def fit(train, test):
    scores = score(train_models(train), np.concatenate([g[2] for g in test]))
    start = 0
    for issue, keys, v, hits in test:
        row = {"issue": issue}
        for name, val in scores.items():
            s = val[start : start + len(keys)]
            row[name] = int((s >= s[hits].max()).sum()) if hits.any() else 0
            if name == "blend":
                row["top"] = json.dumps(
                    [keys[i] for i in np.argsort(-s, kind="stable")[:10]],
                    separators=(",", ":"),
                )
        start += len(keys)
        yield row


def main(repo):
    train = load("kafka")
    if repo == "kafka":
        results = []
        for a, b in KFold(5, shuffle=True, random_state=51).split(train):
            results.extend(fit([train[i] for i in a], [train[i] for i in b]))
    else:
        results = list(fit(train, load(repo)))
    write(repo + "-learned", sorted(results, key=lambda r: r["issue"]))
    print(
        repo,
        len(results),
        {
            k: sum(0 < r[k] <= 10 for r in results)
            for k in ("plain", "learned", "blend")
        },
    )


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main(sys.argv[2])
