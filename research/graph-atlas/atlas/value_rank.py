import sys, json, gzip, zipfile
import numpy as np
from threadpoolctl import threadpool_limits
from sklearn.ensemble import HistGradientBoostingClassifier
from .data import root
from .report import by_key, hit, save
from .rerank import cols, assemble, train, scores, rr, old, test, pack
from .transfer import rank

test5 = ["content", "infra", "related"]
development = old + test
inputs = cols["full"] + list(range(112, 127))


def extend(row):
    meta, keys, x, y = row
    suffix = meta["repo"] + "/" + meta["issue"] + ".gz"

    def get(group):
        return json.loads(gzip.decompress((root / group / suffix).read_bytes()))

    extra = get("valueflow")
    gold = set(get("remote")["gold"])
    assert extra["issue"] == meta["issue"]
    new = extra["added"]
    assert not set(keys).intersection(new) and len(new) == len(set(new)) <= 300
    ordered = keys + new
    assert set(extra["values"]) <= set(ordered)
    a = np.array(
        [extra["values"].get(k, [0] * 15) for k in ordered], dtype=np.float32
    ).reshape(-1, 15)
    features = np.concatenate((np.pad(x, ((0, len(new)), (0, 0))), a), axis=1)
    target = np.array([k in gold for k in ordered], dtype=bool)
    np.testing.assert_array_equal(y, target[: len(keys)])
    return meta, ordered, features, target, len(keys)


def fit(rows):
    x = np.concatenate([r[2] for r in rows])
    y = np.concatenate([r[3] for r in rows])
    return HistGradientBoostingClassifier(
        max_iter=52,
        max_leaf_nodes=6,
        min_samples_leaf=18,
        l2_regularization=1.5,
        learning_rate=0.08,
        early_stopping=False,
        random_state=71,
    ).fit(x[:, inputs], y)


def combine(base, learned, v):
    prior = np.pad(base, (0, len(v) - len(base)))
    field = v[:, 0] + 0.3 * v[:, 1]
    direct = np.minimum(1, v[:, 5] / 16) + v[:, 7]
    strong = (v[:, 7] >= 0.5) & (v[:, 8] == 0)
    match = 0.5 * field + 0.38 * strong
    nearby = v[:, 11] + 0.7 * v[:, 12] + 0.1 * v[:, 13]
    votes = prior + rr(learned)
    return dict(
        model=learned,
        exact=field * 4 + direct + nearby * 0.015,
        votes=votes,
        field=prior + 0.5 * field,
        symbol=prior + 0.38 * strong,
        signal=prior + match,
        selective=prior + 0.5 * field + 0.38 * strong * (np.sum(strong) == 1),
        joint=votes + match,
        soft=prior + 0.12 * direct + 0.5 * field + 0.03 * np.log1p(nearby),
    )


def evaluate(data, train_rows):
    trained = train(train_rows)
    clf = fit([extend(r) for r in train_rows])
    for row in data:
        meta, keys, x, y, n = extend(row)
        before = scores(trained, x[:n, :112])["state"] if n else np.zeros(0)
        learned = clf.decision_function(x[:, inputs]) if len(x) else np.zeros(0)
        v = x[:, 112:]
        result = dict(
            **meta,
            original_size=n,
            pool=len(x),
            previous=int(y[:n].sum()),
            retrieved=int(y.sum()),
            state=rank(before, y[:n]),
        )
        masks = dict(
            typed=v[:, 0] > 0,
            written=v[:, 1] > 0,
            literal=v[:, 2] > 0,
            distinctive=(v[:, 7] >= 0.5) & (v[:, 8] == 0),
            caller=v[:, 11] > 0,
            callee=v[:, 12] > 0,
            owner=v[:, 13] > 0,
        )
        for k, mask in masks.items():
            result[k] = int(mask.sum())
            result[k + "_gold"] = int((mask & y).sum())
        for name, value in combine(before, learned, v).items():
            result[name] = rank(value, y)
            if name in ("signal", "joint", "soft", "selective"):
                result[name + "_top"] = json.dumps(
                    [keys[i] for i in np.argsort(-value, kind="stable")[:10]],
                    separators=(",", ":"),
                )
        yield result


def archive(name, rows):
    with zipfile.ZipFile("valueflow-" + name + ".zip", "w") as out:
        for meta, *_ in rows:
            path = "valueflow/" + meta["repo"] + "/" + meta["issue"] + ".gz"
            raw = (root / path).read_bytes()
            d = json.loads(gzip.decompress(raw))
            assert (
                set(d) == {"issue", "proof", "values", "added"}
                and d["issue"] == meta["issue"]
            )
            assert all(len(v) == 15 and ".java:" in k for k, v in d["values"].items())
            assert all(
                kind in ("literal", "field") and k in d["values"] and 1 <= n <= 64
                for kind, k, n in d["proof"]
            )
            out.writestr(zipfile.ZipInfo(path), raw)


def run(phase):
    n = {"early": 1, "late": 3, "fourth": 5, "test": 7}[phase]
    training = [r for w in development[:n] for r in assemble(w) if r[0]["strict"]]
    data = [
        r
        for w in (development[n : n + 2] if phase != "test" else test5)
        for r in assemble(w)
        if phase == "test" or r[0]["strict"]
    ]
    assert not {r[0]["repo"] for r in data} & {r[0]["repo"] for r in training}
    print(phase, len(training), len(data), flush=True)
    if phase == "fourth":
        archive("training", training + data)
    if phase == "test":
        archive("test", data)
        pack("fifth", data)
    rows = list(evaluate(data, training))
    check = by_key("fifth-overlap")
    for r in rows:
        r["clean"] = int(
            phase != "test"
            or (
                r["repo"] != "jackrabbit"
                and not any(check[r["issue"]][k] for k in ("raw", "words", "source"))
            )
        )
    if phase != "test":
        last = by_key("rerank-" + ("test" if phase == "fourth" else phase))
        assert all(r["state"] == int(last[r["issue"]]["state"]) for r in rows)
    save("values-" + phase, rows)
    chosen = [r for r in rows if r["strict"] and r["clean"]]
    print(
        len(chosen),
        sum(bool(r["previous"]) for r in chosen),
        sum(bool(r["retrieved"]) for r in chosen),
        {
            m: sum(hit(r, m) for r in chosen)
            for m in "state model exact votes field symbol signal joint soft selective".split()
        },
    )
    for r in chosen:
        if (
            hit(r, "state") != hit(r, "signal")
            or r["typed_gold"]
            or r["distinctive_gold"]
        ):
            print(
                r["issue"],
                r["state"],
                r["signal"],
                r["typed_gold"],
                r["distinctive_gold"],
                r["typed"],
                r["distinctive"],
            )


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        run(sys.argv[2])
