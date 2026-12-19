import gzip, json, sys, zipfile
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from threadpoolctl import threadpool_limits
from .compare import waves
from .sets import collection, ninth_projects, tenth_projects
from .data import root
from .report import read, save, hit

columns = {
    "plain": [*range(77), 82],
    "bridge": list(range(85)),
    "uniform": list(range(65, 85)),
    "hint": list(range(90)),
}
cohorts = ["study", "systems", "storage"]
projects = {
    "study": waves["dev"] + waves["wave1"],
    "ninth": ninth_projects,
    "tenth": tenth_projects,
    **waves,
}


def load(name):
    selected = (
        {r["issue"] for r in read("stages-" + name) if int(r["strict"])}
        if name in cohorts
        else {
            r["issue"]
            for r in read(collection(name) + "-pairs")
            if r["repo"] in projects[name]
        }
    )
    result = []
    for p in projects[name]:
        for f in sorted((root / "handoff" / p).glob("*.gz")):

            def unpack(kind):
                return json.loads(
                    gzip.decompress((root / kind / p / f.name).read_bytes())
                )

            remote, extra, new = map(unpack, ["remote", "producer", "handoff"])
            assert remote["issue"] == extra["issue"] == new["issue"] == f.stem
            keys = list(new["values"])
            old = remote["features"]
            overlay = extra["values"]
            assert old.keys() <= overlay.keys() <= new["values"].keys()
            a = np.array(
                [
                    old.get(k, [0] * 40) + overlay.get(k, [0] * 23) + new["values"][k]
                    for k in keys
                ],
                dtype=np.float32,
            ).reshape(-1, 90)
            gold = set(remote["gold"])
            y = np.array([k in gold for k in keys], dtype=bool)
            visible = bool(np.any(y & (a[:, 40] > 0)))
            eligible = (a[:, 3] == 0) & (a[:, 4] == 0) & (a[:, 40] == 0)
            meta = dict(
                issue=f.stem,
                repo=p,
                scope=remote["scope"],
                strict=int(remote["scope"] == "remote" and not visible),
                gold=len(gold),
                methods=new["methods"],
                original=int(sum(k in overlay for k in gold)),
                witness=int(any(z[1] in gold for z in new["proof"])),
            )
            assert name not in cohorts or meta["strict"]
            result.append(
                (
                    meta,
                    [k for k, ok in zip(keys, eligible) if ok],
                    a[eligible],
                    y[eligible],
                )
            )
    assert len(result) == len(selected) and {r[0]["issue"] for r in result} == selected
    return result


def fit(rows):
    x = np.concatenate([r[2] for r in rows])
    y = np.concatenate([r[3] for r in rows])
    trained = {}
    for m, cols in columns.items():
        valid = np.ones(len(x), dtype=bool) if m == "hint" else x[:, 63] > 0
        clf = HistGradientBoostingClassifier(
            max_iter=52,
            max_leaf_nodes=6,
            min_samples_leaf=18,
            l2_regularization=1.5,
            learning_rate=0.08,
            early_stopping=False,
            random_state=71,
        )
        clf.fit(x[valid][:, cols], y[valid])
        trained[m] = clf
    return trained


def rank(v, y):
    if not y.any():
        return 0
    return int(np.sum(v >= v[y].max()))


def predict(rows, trained):
    for meta, keys, x, y in rows:
        mask = x[:, 63] > 0
        r = dict(
            **meta,
            candidates=int(mask.sum()),
            retrieved=int(np.sum(y & mask)),
            with_title=int(y.sum()),
            new_symbols=int(np.sum(y & (x[:, 82] > 0))),
            new_pairs=int(np.sum(y & (x[:, 83] > 0))),
            new_rare=int(np.sum(y & (x[:, 84] > 0))),
        )
        scores = {
            m: clf.decision_function(x[:, columns[m]]) if len(x) else np.array([])
            for m, clf in trained.items()
        }
        scores["mixed"] = (scores["plain"] + scores["bridge"]) / 2
        scores["field"] = scores["mixed"] + 1.25 * (x[:, 58] > 0) + 0.5 * (x[:, 59] > 0)
        scores["rescue"] = np.maximum(scores["mixed"], scores["uniform"] - 0.65)
        scores["combined"] = (scores["mixed"] + scores["hint"]) * 0.5
        scores["names"] = x[:, 82]
        scores["title"] = x[:, 89]
        for m, v in scores.items():
            valid = (
                np.ones(len(y), dtype=bool)
                if m in ("hint", "title", "combined")
                else mask
            )
            if m in ("names", "title"):
                valid = valid & (v > 0)
            r[m] = rank(v[valid], y[valid])
            if m in ("bridge", "mixed", "rescue", "hint", "combined"):
                sub = np.where(valid)[0]
                r[m + "_top"] = json.dumps(
                    [keys[i] for i in sub[np.argsort(-v[sub], kind="stable")[:10]]],
                    separators=(",", ":"),
                )
        yield r


def snapshot(name, rows):
    found = set()
    with zipfile.ZipFile("handoff-" + name + ".zip", "w") as archive:
        for r in rows:
            path = "handoff/" + r["repo"] + "/" + r["issue"] + ".gz"
            d = (root / path).read_bytes()
            data = json.loads(gzip.decompress(d))
            assert data["issue"] == r["issue"] and set(data) == {
                "issue",
                "methods",
                "values",
                "proof",
            }
            assert all(
                len(v) == 27 and ".java:" in k for k, v in data["values"].items()
            )
            assert r["issue"] not in found
            found.add(r["issue"])
            archive.writestr(zipfile.ZipInfo(path), d)


def run(name):
    if name == "explore":
        training = load("study")
        test = load("systems") + load("storage")
        snapshot("training", [r[0] for r in training + test])
    else:
        training = [r for w in cohorts for r in load(w)]
        test = load(name)
        snapshot(name, [r[0] for r in test])
    assert not {r[0]["repo"] for r in training} & {r[0]["repo"] for r in test}
    rows = list(predict(test, fit(training)))
    save("transfer-" + name, rows)
    for project in ["all", *sorted({r["repo"] for r in rows})]:
        data = [
            r
            for r in rows
            if r["strict"] and (project == "all" or r["repo"] == project)
        ]
        print(
            project,
            len(data),
            {
                k: sum(r[k] > 0 for r in data)
                for k in ("original", "retrieved", "witness", "with_title")
            },
            {
                k: sum(hit(r, k) for r in data)
                for k in (
                    "names",
                    "plain",
                    "bridge",
                    "mixed",
                    "field",
                    "uniform",
                    "rescue",
                    "title",
                    "hint",
                    "combined",
                )
            },
            flush=True,
        )


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        run(sys.argv[2])
