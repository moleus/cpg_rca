"""One held-out repository per fold. Lists, method IDs and evaluators remain independent."""

from common_a import AD, HARD, CACHE, old, indexed, jsondata, cases, by, write
from header_model import FEATURES
from model import positive, flags, hitrank, serialize
from bundle import parts, COL
import numpy as np
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import json, sys, gzip
import fast

COLUMNS = FEATURES + [
    "todo",
    "file_todo",
    "conditions",
    "writes",
    "units",
    "code_units",
    "start",
    "end",
    "changes",
    "last30",
    "nearest",
    "month",
    "with_logger",
    "routes",
    "data_flow",
    "match",
    "unit_count",
]
T = "logs score_logs site site_file tokens span".split()
L = "from_site to_site near_site degree".split()
E = "add_headers score_add_headers".split()
J = "add_frames score_add_frames add_jvm score_add_jvm frame frame_line stack_file".split()
S = "from_stack to_stack near_stack second".split()
D = "changes last30 nearest month with_logger todo file_todo conditions writes".split()
M = "match unit_count".split()
PANELS = {
    "text": T,
    "calls": T + L,
    "headers": T + L + E,
    "jvm": T + E + J,
    "graph": T + L + E + J + S,
    "markers": T + L + E + J + S + ["todo", "file_todo"],
    "edits": T + L + E + J + S + D[:5],
    "structure": T + L + E + J + S + D[-2:],
    "history": T + L + E + J + S + D,
    "measures": T + L + E + J + S + D + M,
}
STORE = AD / "forests"


def c(a, k):
    return a[:, COLUMNS.index(k)]


def anyof(a, cols):
    return np.any(a[:, [COLUMNS.index(x) for x in cols]] > 0, axis=1)


def masks(a):
    t = anyof(a, ["logs", "site"])
    l = t | anyof(a, ["from_site", "to_site"])
    h = l | (c(a, "add_headers") > 0)
    j = anyof(a, ["add_frames", "add_jvm", "frame"])
    broad = h | j | anyof(a, ["from_stack", "to_stack"])
    return dict(
        text=t,
        calls=l,
        headers=h,
        jvm=(t | j | (c(a, "add_headers") > 0)),
        graph=broad,
        markers=broad,
        edits=broad,
        structure=broad,
        history=broad,
        measures=broad,
    )


def assemble(repo, hist, truth, meta):
    with np.load(HARD / "header" / (repo + ".npz"), allow_pickle=False) as g:
        x = g["data"]
        keys = g["keys"].tolist()
        bounds = g["bounds"]
    with np.load(AD / "signals" / (repo + ".npz"), allow_pickle=False) as g:
        sig = g["data"]
        assert g["keys"].tolist() == keys and np.array_equal(g["bounds"], bounds)
    routecols = [
        COL[k]
        for k in "caller all nearest typed_all typed_nearest value guard flow typed_flow argument param_caller catch returned state exit writer assignment".split()
    ]
    dest = []
    for k, i, j, (k2, raw) in zip(keys, bounds, bounds[1:], parts(repo), strict=False):
        assert k == k2
        a = x[i:j]
        u = sig[i:j]
        hh = hist[k]
        seen = raw[:, routecols] > 0
        mapping = {
            (int(raw[h, 0]), int(raw[h, 1])): (
                int(seen[h].sum()),
                int(seen[h, 5:].sum()),
            )
            for h in np.flatnonzero(seen.any(axis=1))
        }
        extra = np.array(
            [
                hh.get(f, [0] * 5)
                + list(mapping.get((f, b), (0, 0)))
                + [(int(q) & int(z)).bit_count(), int(q).bit_count()]
                for (f, b), q, z in zip(a[:, :2].tolist(), u[:, 4], u[:, 5])
            ],
            np.int32,
        ).reshape(len(a), 9)
        v = np.column_stack([a, u, extra])
        y = flags(v, positive(truth[k]))
        assert v.shape[1] == len(COLUMNS)
        use = masks(v)["graph"]
        assert use.sum() == int(meta[k]["header_size"]) and y[use].sum() == int(
            meta[k]["header_covered"]
        )
        dest.append((k, v[use], y[use]))
    assert len(dest) == len(keys)
    return dest


def setup():
    hist = defaultdict(dict)
    for r in old("history.csv.gz"):
        hist[r["issue"]][int(r["file"])] = [
            int(r[k]) for k in "changes last30 nearest month co_log".split()
        ]
    truth = indexed(jsondata("answers"))
    meta = cases()
    for repo in sorted(by(meta.values(), "repo")):
        data = assemble(repo, hist, truth, meta)
        lengths = [len(a) for k, a, y in data]
        for tag, arr in [
            ("x", np.concatenate([a for k, a, y in data])),
            ("y", np.concatenate([y for k, a, y in data])),
        ]:
            np.save(CACHE / (repo + "_" + tag + ".npy"), arr, allow_pickle=False)
        (CACHE / (repo + ".json")).write_text(
            json.dumps([[k for k, a, y in data], np.cumsum([0] + lengths).tolist()])
        )
        print("assembled", repo, sum(lengths), flush=True)


def matrix(repo):
    return [
        np.load(CACHE / (repo + "_" + tag + ".npy"), mmap_mode="r", allow_pickle=False)
        for tag in ("x", "y")
    ]


def select(x, cols):
    return np.ascontiguousarray(
        x[:, [COLUMNS.index(k) for k in cols]], dtype=np.float32
    )


def rankpoints(scores):
    ranked = np.zeros(len(scores), np.int32)
    ok = scores > 0
    values = scores[ok]
    ranked[ok] = len(values) - np.searchsorted(np.sort(values), values)
    return ranked


def run(test):
    fast.TEMP = CACHE / ("cpp_" + test)
    fast.TEMP.mkdir(exist_ok=True)
    split = sorted(by(cases().values(), "repo"))
    models = {}
    if "--fit" in sys.argv:
        from sklearn.ensemble import HistGradientBoostingClassifier

        train = []
        labels = []
        for idx, r in enumerate(split):
            if r == test:
                continue
            u, v = matrix(r)
            keep = v | (np.random.default_rng(9001 + idx).random(len(u)) < 0.125)
            train.append(u[keep])
            labels.append(v[keep])
        inputs = np.concatenate(train)
        truth = np.concatenate(labels)
        use = masks(inputs)
        for key, panel in PANELS.items():
            b = select(inputs[use[key]], panel)
            y = truth[use[key]]
            model = HistGradientBoostingClassifier(
                learning_rate=0.09,
                max_iter=45,
                max_leaf_nodes=15,
                min_samples_leaf=55,
                max_depth=5,
                l2_regularization=1.0,
                early_stopping=False,
                random_state=20261219,
            )
            model.fit(b, y, sample_weight=np.where(y, 7.5, 1.0))
            artifact = serialize(model)
            assert np.allclose(
                fast.score(artifact, b[::97]) - 100,
                model.decision_function(b[::97]),
                rtol=0.0,
                atol=1.0e-8,
            )
            models[key] = dict(
                panel=panel, artifact=artifact, train_rows=len(y), positive=int(y.sum())
            )
        STORE.mkdir(exist_ok=True)
        with gzip.GzipFile(
            filename=str(STORE / (test + ".json.gz")), mode="wb", mtime=0
        ) as f:
            f.write(
                json.dumps(
                    dict(train=[r for r in split if r != test], models=models),
                    separators=(",", ":"),
                ).encode()
            )
    with gzip.open(STORE / (test + ".json.gz")) as f:
        saved = json.load(f)
    assert saved["train"] == [r for r in split if r != test]
    models = saved["models"]
    x, y = matrix(test)
    keys, bounds = json.loads((CACHE / (test + ".json")).read_bytes())
    use = masks(x)
    results = {}
    for name, panel in PANELS.items():
        spec = models[name]
        assert spec["panel"] == panel
        v = fast.score(spec["artifact"], select(x, panel))
        results[name] = np.where(use[name], v, 0.0)
        if name in ["text", "jvm"]:
            results[name + "_common"] = v
        if name == "graph":
            for alt, drop in [
                ("no_edges", S + L),
                ("no_frame", S + J + ["second"]),
                ("no_logger", L[:3] + ["site", "site_file"]),
            ]:
                inp = select(x, panel)
                inp[:, [panel.index(k) for k in drop]] = 0
                results[alt] = fast.score(spec["artifact"], inp)
            rng = np.random.default_rng(12345)
            perm = np.arange(len(x))
            tier = (
                anyof(x, ["frame", "site"]).astype(int) * 4
                + anyof(x, ["site_file", "stack_file"]).astype(int) * 2
                + ((c(x, "logs") > 0) & (c(x, "logs") <= 10)).astype(int)
            )
            for i, j in zip(bounds, bounds[1:]):
                for h in np.unique(tier[i:j]):
                    pos = np.flatnonzero(tier[i:j] == h) + i
                    perm[pos] = rng.permutation(pos)
            inp = select(x, panel)
            for f in S + L:
                inp[:, panel.index(f)] = inp[perm, panel.index(f)]
            results["shuffle"] = fast.score(spec["artifact"], inp)
        if name == "measures":
            inp = select(x, panel)
            for n, (i, j) in enumerate(zip(bounds, bounds[1:])):
                t = (n + 1) % len(keys)
                q = int(c(x, "units")[bounds[t]]) if bounds[t + 1] > bounds[t] else 0
                inp[i:j, panel.index("match")] = [
                    (int(w) & q).bit_count() for w in c(x[i:j], "code_units")
                ]
                inp[i:j, panel.index("unit_count")] = q.bit_count()
            results["placebo"] = fast.score(spec["artifact"], inp)
    out = []
    cards = []
    for k, i, j in zip(keys, bounds, bounds[1:]):
        z = x[i:j]
        gold = y[i:j]
        v = {name: score[i:j] for name, score in results.items()}
        edge = anyof(
            z, ["frame", "site", "from_site", "to_site", "from_stack", "to_stack"]
        )
        anchors = anyof(z, ["frame", "site"])
        flow = c(z, "data_flow") > 0
        routes = c(z, "routes") > 0
        v["gate"] = v["graph"] * edge
        v["gate_flow"] = v["graph"] * (edge | flow)
        v["gate_all"] = v["graph"] * (edge | routes)
        v["fallback"] = v["gate_all"] if (edge | routes).any() else v["graph"]
        v["soft"] = v["graph"] + 0.3 * (edge | routes)
        v["mask"] = v["graph"] * (~anchors)
        rp = {
            nm: rankpoints(v[nm])
            for nm in [
                "text",
                "calls",
                "headers",
                "jvm",
                "graph",
                "history",
                "measures",
            ]
        }

        def fuse(tags):
            return sum(np.where(rp[t] > 0, 1.0 / (10 + rp[t]), 0.0) for t in tags)

        v["fusion"] = fuse(["text", "headers", "jvm", "history"])
        v["redundant"] = fuse(["jvm", "graph", "history", "measures"])
        v["hybrid"] = fuse(["text", "graph"])
        v["history_soft"] = v["history"] + 0.3 * (edge | routes)
        r = dict(issue=k, repo=test)
        for name, a in {
            **{
                t: mask[i:j]
                for t, mask in use.items()
                if t in ["text", "calls", "headers", "jvm", "graph"]
            },
            "gate": edge,
            "gate_flow": edge | flow,
            "gate_all": edge | routes,
            "todo": c(z, "todo") > 0,
            "debt_file": c(z, "file_todo") > 0,
            "frame": c(z, "frame") > 0,
            "metric": c(z, "match") > 0,
        }.items():
            r["n_" + name] = int(a.sum())
            r["can_" + name] = int((a & gold).any())
        for name, a in v.items():
            r[name] = hitrank(a, gold)
        for nm in ("text", "graph", "history", "fusion"):
            a = v[nm]
            r["confidence_" + nm] = (
                round(float(a.max() - (0 if nm == "fusion" else 100)), 7)
                if (a > 0).any()
                else -100
            )
            r["gap_" + nm] = (
                round(float(np.diff(np.sort(a)[-2:])[0]), 7) if len(a) > 1 else 0
            )
        for nm in ("text", "headers", "jvm", "history", "graph"):
            for other in ("graph", "history"):
                if nm == other:
                    continue
                l = (rp[nm] > 0) & (rp[nm] <= 10)
                b = (rp[other] > 0) & (rp[other] <= 10)
                r[nm + "_" + other + "_overlap"] = int((l & b).sum())
        r["units"] = int(c(z, "units")[0]) if len(z) else 0
        out.append(r)
        for pos in np.flatnonzero((rp["graph"] > 0) & (rp["graph"] <= 10)):
            cards.append(
                dict(
                    issue=k,
                    rank=int(rp["graph"][pos]),
                    file=int(z[pos, 0]),
                    byte=int(z[pos, 1]),
                    lo=int(c(z, "start")[pos]),
                    hi=int(c(z, "end")[pos]),
                    match=int(gold[pos]),
                    **{
                        col: int(c(z, col)[pos])
                        for col in [
                            "logs",
                            "add_headers",
                            "add_jvm",
                            "site",
                            "frame",
                            "from_stack",
                            "to_stack",
                            "from_site",
                            "to_site",
                            "data_flow",
                            "todo",
                            "changes",
                            "match",
                        ]
                        if col != "match"
                    },
                )
            )
    print("tested", test, len(out), flush=True)
    return out, cards


if __name__ == "__main__":
    if "--reuse" not in sys.argv:
        setup()
    with ProcessPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(run, sorted(by(cases().values(), "repo"))))
    write("cv.csv", sum([r for r, cards in results], []))
    write("candidates.csv", sum([cards for r, cards in results], []))
