import gzip, json, sys, zipfile
from collections import Counter
import numpy as np
from threadpoolctl import threadpool_limits
from sklearn.ensemble import HistGradientBoostingClassifier
from .compare import waves
from .data import root
from .report import by_key, hit, save

development = waves["dev"] + waves["wave1"]
textcols = [*range(18), *range(28, 35), *range(40, 45), *range(47, 51)]
models = {
    "decoded": textcols,
    "history": textcols + [45, 46],
    "routes": list(range(57)),
    "producers": list(range(63)),
    "hidden": list(range(63)),
}


def data(p):
    for path in sorted((root / "remote" / p).glob("*.gz")):
        d = json.loads(gzip.decompress(path.read_bytes()))
        extra = json.loads(
            gzip.decompress((root / "producer" / p / path.name).read_bytes())
        )
        assert d["issue"] == path.stem == extra["issue"] and d["repo"] == p
        keys = list(extra["values"])
        old = d.pop("features")
        assert old.keys() <= extra["values"].keys()
        x = np.array(
            [old.get(k, [0.0] * 40) + extra["values"][k] for k in keys],
            dtype=np.float64,
        ).reshape(-1, 63)
        gold = set(d["gold"])
        y = np.array([k in gold for k in keys], dtype=bool)
        d["prior"] = len(old.keys() & gold)
        d["proof"] = [ev for ev in extra["proof"] if ev[1][-1] in gold]
        yield d, keys, x, y


def fit(groups):
    x = np.concatenate([g[2] for g in groups])
    y = np.concatenate([g[3] for g in groups])
    assert np.isfinite(x).all()
    result = {}
    for m, cols in models.items():
        subset = np.ones(len(x), dtype=bool)
        if m == "hidden":
            subset = (x[:, 3] == 0) & (x[:, 4] == 0) & (x[:, 40] == 0)
        model = HistGradientBoostingClassifier(
            max_iter=70,
            max_leaf_nodes=7,
            min_samples_leaf=24,
            learning_rate=0.07,
            early_stopping=False,
            l2_regularization=1.5,
            random_state=71,
        )
        model.fit(x[subset][:, cols], y[subset])
        result[m] = model
    return result


def last_rank(scores, y):
    if not y.any():
        return 0
    return int(np.sum(scores >= np.max(scores[y])))


def infer(trained, x):
    val = {
        m: clf.decision_function(x[:, models[m]]) if len(x) else np.array([])
        for m, clf in trained.items()
    }
    cost = 8 * (x[:, 3] + x[:, 4])
    for m in val:
        val[m] -= cost
    val["hidden"] -= 10 * (x[:, 40] > 0)
    val["paired"] = (val["producers"] + val["history"]) * 0.5
    val["split"] = val["hidden"].copy()
    visible = np.where((x[:, 40] > 0) & (cost == 0))[0]
    top = visible[np.argsort(-val["paired"][visible], kind="stable")[:3]]
    val["split"][top] = 100 + val["paired"][top]
    val["priority"] = np.where(x[:, 40] > 0, x[:, 40], -1.0)
    return val


def predict(trained, groups):
    for r, keys, x, y in groups:
        val = infer(trained, x)
        row = dict(
            issue=r["issue"],
            repo=r["repo"],
            scope=r["scope"],
            prior=r["prior"],
            retrieved=int(y.sum()),
            candidates=len(keys),
            visible=int(any(y & (x[:, 40] > 0))),
            framed=int(any(y & (x[:, 32] > 0.001))),
            proof_hits=len(r["proof"]),
            via=" ".join(sorted(set(s[0] for s in r["proof"]))),
        )
        for m, v in val.items():
            row[m] = last_rank(v, y) if m != "priority" or row["visible"] else 0
        for method in ("producers", "split"):
            row[method + "_top"] = json.dumps(
                [keys[i] for i in np.argsort(-val[method], kind="stable")[:10]],
                separators=(",", ":"),
            )
        yield row


def summarize(out):
    for name in ["remote", "off_stack", "unresolved", "all"]:
        rows = [
            r
            for r in out
            if name == "all"
            or r["scope"] == name
            or (name == "off_stack" and r["scope"] == "remote" and not r["visible"])
        ]
        print(
            name,
            len(rows),
            "retrieved",
            sum(bool(r["retrieved"]) for r in rows),
            "via",
            sum(bool(r["proof_hits"]) for r in rows),
            {
                m: sum(hit(r, m) for r in rows)
                for m in [*models, "paired", "split", "priority"]
            },
            flush=True,
        )


def snapshot(name, projects, rows):
    with zipfile.ZipFile("producer-" + name + ".zip", "w") as z:
        seen = set()
        for p in projects:
            for path in sorted((root / "producer" / p).glob("*.gz")):
                buf = path.read_bytes()
                d = json.loads(gzip.decompress(buf))
                assert (
                    set(d) == {"issue", "proof", "values"}
                    and d["issue"] == path.stem
                    and path.stem not in seen
                )
                seen.add(path.stem)
                assert all(len(v) == 23 for v in d["values"].values())
                z.writestr(zipfile.ZipInfo(f"producer/{p}/{path.name}"), buf)
        assert seen == {r["issue"] for r in rows}


def main(name):
    train = {p: list(data(p)) for p in development}
    assert [len(train[p]) for p in development] == [231, 40, 57, 67]
    out = []
    if name == "study":
        projects = development
        for p in projects:
            trained = fit([g for q in development if p != q for g in train[q]])
            pred = list(predict(trained, train[p]))
            print(p, flush=True)
            summarize(pred)
            out += pred
    else:
        projects = waves[name]
        assert set(projects).isdisjoint(development)
        trained = fit([g for q in development for g in train[q]])
        for p in projects:
            out += list(predict(trained, list(data(p))))
        assert {r["issue"] for r in out} == by_key("mechanism-" + name).keys()
    print(name, Counter(r["scope"] for r in out))
    summarize(out)
    save("producer-" + name, out)
    snapshot(name, projects, out)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main(sys.argv[2])
