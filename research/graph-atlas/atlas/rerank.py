import sys, json, gzip, zipfile
import numpy as np
from threadpoolctl import threadpool_limits
from sklearn.ensemble import HistGradientBoostingClassifier
from .data import root
from .report import by_key, hit, save
from .transfer import load, columns, rank

old = ["study", "systems", "storage", "batch", "services"]
test = ["dataapps", "frameworks"]
cols = {
    "legacy": columns["bridge"],
    "context": columns["bridge"] + list(range(98, 112)),
    "full": columns["bridge"] + list(range(90, 112)),
}


def assemble(w):
    rows = []
    for meta, keys, x, y in load(w):
        if w in old and not meta["strict"]:
            continue
        f = root / "gaps" / meta["repo"] / (meta["issue"] + ".gz")
        d = json.loads(gzip.decompress(f.read_bytes()))
        assert d["issue"] == meta["issue"]
        use = x[:, 63] > 0
        names = [k for k, ok in zip(keys, use) if ok]
        a = np.array([d["values"][k] for k in names], dtype=np.float32).reshape(-1, 22)
        z = np.concatenate((x[use], a), axis=1)
        rows.append((meta, names, z, y[use]))
    return rows


def train(rows):
    x = np.concatenate([r[2] for r in rows])
    y = np.concatenate([r[3] for r in rows])
    models = {}
    for m, indices in cols.items():
        clf = HistGradientBoostingClassifier(
            max_iter=52,
            max_leaf_nodes=6,
            min_samples_leaf=18,
            l2_regularization=1.5,
            learning_rate=0.08,
            early_stopping=False,
            random_state=71,
        )
        clf.fit(x[:, indices], y)
        models[m] = clf
    return models


def rr(values, cutoff=10):
    if not len(values):
        return values
    return 1 / (cutoff + len(values) - np.searchsorted(np.sort(values), values))


def scores(trained, x):
    s = {
        m: clf.decision_function(x[:, cols[m]]) if len(x) else np.array([])
        for m, clf in trained.items()
    }
    s["names"] = x[:, 82]
    s["terms"] = (
        x[:, 105]
        + 0.95 * x[:, 102]
        + 0.25 * x[:, 103]
        + 0.2 * x[:, 110]
        + 0.33 * x[:, 107]
    )
    s["fusion"] = rr(s["full"]) + rr(s["legacy"]) + rr(s["names"]) + rr(s["terms"])
    s["context_mix"] = rr(s["context"]) + rr(s["names"]) + rr(s["legacy"])
    guard = (x[:, 91] > 0) & (x[:, 90] > 0)
    override = (x[:, 92] > 0) & (x[:, 90] > 0)
    binding = x[:, 93] > 0
    s["state"] = s["fusion"] + 0.5 * (guard | override)
    s["specific"] = s["state"] + 0.4 * binding
    s["narrow"] = (
        s["fusion"]
        + 0.5 * ((guard | override) & (x[:, 95] > 0))
        + 0.4 * (binding & (x[:, 96] > 0))
    )
    return s


def evaluate(rows, trained):
    for meta, keys, x, y in rows:
        result = dict(**meta, candidates=len(x), retrieved=int(y.sum()))
        for j, k in enumerate(["guard", "override", "key"], 91):
            result[k] = int(np.sum(x[:, j] > 0))
            result[k + "_gold"] = int(np.sum(y & (x[:, j] > 0)))
        for m, v in scores(trained, x).items():
            mask = (v > 0) if m in ("names", "terms") else np.ones(len(y), dtype=bool)
            result[m] = rank(v[mask], y[mask])
            if m in ("state", "specific", "fusion", "narrow"):
                result[m + "_top"] = json.dumps(
                    [keys[i] for i in np.argsort(-v, kind="stable")[:10]],
                    separators=(",", ":"),
                )
        yield result


def pack(name, rows):
    with zipfile.ZipFile("gaps-" + name + ".zip", "w") as archive:
        for meta, keys, x, y in rows:
            path = "gaps/" + meta["repo"] + "/" + meta["issue"] + ".gz"
            raw = (root / path).read_bytes()
            d = json.loads(gzip.decompress(raw))
            assert (
                set(d) == {"issue", "proof", "values"} and d["issue"] == meta["issue"]
            )
            assert all(len(v) == 22 and ".java:" in k for k, v in d["values"].items())
            assert all(
                k in d["values"] and kind in ("key", "guard", "override")
                for k, kind, _ in d["proof"]
            )
            archive.writestr(zipfile.ZipInfo(path), raw)


def run(phase):
    n = {"early": 1, "late": 3, "test": 5}[phase]
    training = [r for w in old[:n] for r in assemble(w)]
    testing = [
        r for w in (old[n : n + 2] if phase != "test" else test) for r in assemble(w)
    ]
    assert not {r[0]["repo"] for r in training} & {r[0]["repo"] for r in testing}
    print(len(training), len(testing), flush=True)
    pack(
        "training" if phase == "late" else phase,
        training + testing if phase == "late" else testing,
    )
    fitted = train(training)
    rows = list(evaluate(testing, fitted))
    clean = by_key("fourth-overlap")
    for r in rows:
        r["clean"] = int(
            phase != "test"
            or not any(clean[r["issue"]][f] for f in ["raw", "words", "source"])
        )
    save("rerank-" + phase, rows)
    for project in ["all", *sorted({r["repo"] for r in rows})]:
        eligible = [
            r
            for r in rows
            if r["strict"] and r["clean"] and (project == "all" or r["repo"] == project)
        ]
        print(
            project,
            len(eligible),
            sum(bool(r["retrieved"]) for r in eligible),
            {
                m: sum(hit(r, m) for r in eligible)
                for m in "names terms legacy context full context_mix fusion state specific narrow".split()
            },
            flush=True,
        )


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        run(sys.argv[2])
