"""Fixed feature panels and a portable scorer. Never expose target membership to predict()."""

from common_h import HERE, by, table, jsondata, indexed, write
from bundle import COL, parts
import numpy as np
import json, sys

LOCATION = "logs diag throw frames priority s_log s_diag s_throw s_stack s_pri tokens span frame frame_line site stack_file site_file file_log file_diag plain body masked severe literal residue within".split()
CALLS = "from_stack to_stack near_stack from_site to_site near_site second degree caller all nearest typed_all typed_nearest".split()
SOURCES = "value guard flow typed_flow argument param_caller catch returned state exit writer assignment all_mentions".split()
PRIMARY = {
    "locations": LOCATION,
    "calls": LOCATION + CALLS,
    "full": LOCATION + CALLS + SOURCES,
}
COLUMNS = {
    **PRIMARY,
    "special_text": LOCATION,
    "special_graph": LOCATION + CALLS + SOURCES,
}
MODELS = HERE / "models"


def col(x, name):
    return x[:, COL[name]]


def valid(x, tags):
    return np.any(x[:, [COL[z] for z in tags]] > 0, axis=1)


def marked(x):
    return valid(x, ["site", "frame"])


def positive(ans):
    return {(f, b) for f, b, lo, hi, name, flag in ans["methods"] if flag}


def flags(x, gold):
    return np.fromiter(
        ((i, j) in gold for i, j in x[:, :2].tolist()), bool, count=len(x)
    )


def hitrank(score, y):
    if not y.any():
        return 0
    best = score[y].max()
    return int(np.sum(score >= best)) if best > 0 else 0


def bm(x, y, tag):
    r = col(x, tag)
    values = r[y & (r > 0)]
    return int(values.min()) if len(values) else 0


def serialize(m):
    # No pickled estimators. Only float thresholds and integer feature positions.
    trees = []
    for group in m._predictors:
        nodes = group[0].nodes
        tree = []
        for n in nodes:
            if n["is_leaf"]:
                tree.append([float(n["value"])])
            else:
                tree.append(
                    [
                        int(n["feature_idx"]),
                        float(n["num_threshold"]),
                        int(n["left"]),
                        int(n["right"]),
                    ]
                )
        trees.append(tree)
    return [float(m._baseline_prediction.item()), trees]


def predict(model, x):
    if "--fast" in sys.argv:
        from fast import score

        return score(model, x)
    base, trees = model
    score = np.full(len(x), base)
    for tree in trees:
        states = np.asarray(
            [t if len(t) == 4 else [0, 0, i, i] for i, t in enumerate(tree)]
        )
        vals = np.asarray([t[0] if len(t) == 1 else 0 for t in tree])
        idx = np.zeros(len(x), dtype=np.int32)
        # depth bounded by the fixed training hyperparameters
        for _ in range(5):
            f = states[:, 0].astype(int)[idx]
            left = x[np.arange(len(x)), f] <= states[:, 1][idx]
            idx = np.where(
                left, states[:, 2].astype(int)[idx], states[:, 3].astype(int)[idx]
            )
        score += vals[idx]
    return np.round(score, 9) + 100


def fit():
    from sklearn.ensemble import HistGradientBoostingClassifier

    answers = indexed(jsondata("answers"))
    MODELS.mkdir(exist_ok=True)
    data = []
    truth = []
    difficult = []
    dev = [r for r in table("sample.csv") if r["split"] == "dev"]
    assert len(dev) == 1296 and {x["repo"] for x in dev} == {"hive", "hadoop"}
    for repo in ["hive", "hadoop"]:
        for k, x in parts(repo):
            g = positive(answers[k])
            y = flags(x, g)
            data.append(x)
            truth.append(y)
            difficult.append(
                np.full(len(x), bool(g) and not (marked(x) & y).any()) & ~marked(x)
            )
    x = np.concatenate(data)
    y = np.concatenate(truth)
    s = np.concatenate(difficult)
    del data
    for name, panel in COLUMNS.items():
        subset = s if name.startswith("special") else np.ones(len(x), dtype=bool)
        a = np.ascontiguousarray(
            x[subset][:, [COL[k] for k in panel]], dtype=np.float32
        )
        target = y[subset]
        # Fixed positive weight and no adaptive stopping or use of the transfer cohorts.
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
        m.fit(a, target, sample_weight=np.where(target, 60.0, 1.0))
        artifact = serialize(m)
        test = a[::71]
        assert np.allclose(
            predict(artifact, test) - 100,
            m.decision_function(test),
            atol=1e-8,
            rtol=0.0,
        )
        (MODELS / (name + ".json")).write_text(
            json.dumps(dict(columns=panel, model=artifact), separators=(",", ":"))
            + "\n"
        )
        print(name, len(a), target.sum(), flush=True)


def score_all(repo, tests):
    data = list(parts(repo))
    lengths = [len(x) for k, x in data]
    x = np.concatenate([x for k, x in data])
    start = np.cumsum([0] + lengths)
    # Shuffle entire edge vectors only within the same case, source exposure and text tier.
    rng = np.random.default_rng(20261219)
    perm = np.arange(len(x))
    tier = (
        4 * marked(x).astype(int)
        + 2 * valid(x, ["stack_file", "site_file"]).astype(int)
        + ((col(x, "diag") > 0) & (col(x, "diag") <= 10)).astype(int)
    )
    for lo, hi in zip(start, start[1:]):
        for i in np.unique(tier[lo:hi]):
            pos = np.nonzero(tier[lo:hi] == i)[0] + lo
            perm[pos] = rng.permutation(pos)
    out = {}
    for name in tests:
        model = json.loads((MODELS / (name + ".json")).read_bytes())
        panel = model["columns"]
        assert panel == COLUMNS[name]
        inputs = x[:, [COL[z] for z in panel]]
        out[name] = predict(model["model"], inputs)
        if name == "full":
            for alt, tags in [
                ("shuffled", CALLS + SOURCES),
                ("no_stack_edges", CALLS[:3]),
                ("no_flow", SOURCES),
            ]:
                p = inputs.copy()
                for z in tags:
                    j = panel.index(z)
                    p[:, j] = inputs[perm, j] if alt == "shuffled" else 0
                out[alt] = predict(model["model"], p)
    for (k, v), lo, hi in zip(data, start, start[1:]):
        yield k, v, {name: t[lo:hi] for name, t in out.items()}


def evidence(x):
    obs = marked(x)
    text = valid(
        x,
        [
            "logs",
            "diag",
            "throw",
            "frames",
            "priority",
            "plain",
            "body",
            "masked",
            "severe",
            "literal",
            "residue",
        ],
    )
    adj = valid(x, ["from_stack", "to_stack", "from_site", "to_site", "caller", "all"])
    return dict(
        text=text,
        local=valid(x, ["within", "stack_file", "site_file"]),
        stack=col(x, "frame") > 0,
        logger=col(x, "site") > 0,
        edge=adj,
        second=col(x, "second") > 0,
        slice=valid(x, SOURCES),
        field=valid(x, ["assignment", "writer"]),
        named_stack=valid(x, ["from_stack", "to_stack"]),
        via_logger=valid(x, ["from_site", "to_site"]),
        via_flow=valid(x, ["flow", "guard", "value", "param_caller", "argument"]),
        obs=obs,
    )


def outcome(k, x, ans, models):
    g = positive(ans)
    y = flags(x, g)
    d = evidence(x)
    hits = {t: int((z & y).any()) for t, z in d.items()}
    hard = bool(g) and not hits["obs"]
    cohort = (
        "unmapped"
        if not ans["methods"]
        else "weak_label"
        if not g
        else "logger"
        if hits["logger"]
        else "on_stack"
        if hits["stack"]
        else "hard"
    )
    counts = dict(
        cohort=cohort,
        targets=len(g),
        covered=int(y.sum()),
        pool=len(x),
        **{"in_" + z: v for z, v in hits.items()},
    )
    counts.update({"size_" + z: int(m.sum()) for z, m in d.items()})
    # Retrieval views are scored over the full tree. Values above the view cutoffs are censored as zero.
    ranks = {
        name: bm(x, y, name)
        for name in [
            "logs",
            "diag",
            "throw",
            "frames",
            "priority",
            "plain",
            "body",
            "within",
            "severe",
            "literal",
            "residue",
        ]
    }

    def masked(score):
        return np.where(~d["obs"], score, 0)

    def reciprocal(name):
        r = col(x, name)
        return np.where(r > 0, 1 / (10.0 + r), 0.0)

    baseline = reciprocal("diag")
    votes = (
        baseline
        + reciprocal("logs")
        + reciprocal("throw")
        + reciprocal("frames")
        + reciprocal("priority")
    )
    raw = {
        **models,
        "ensemble": votes,
        "anchor_vote": baseline + 0.1 * d["obs"],
        "stack_line": baseline + 0.1 * (col(x, "frame_line") > 0),
        "adj_vote": baseline + 0.1 * d["edge"],
        "flow_vote": baseline + 0.1 * d["via_flow"],
        "field_vote": baseline + 0.1 * d["field"],
        "diag_mask": masked(baseline),
        "ensemble_mask": masked(votes),
    }
    for nm in ["locations", "calls", "full"]:
        if nm in models:
            raw[nm + "_mask"] = masked(models[nm])
    for name in ["special_text", "special_graph"]:
        if name in raw:
            raw[name] = masked(raw[name])
    for name, v in raw.items():
        ranks[name] = hitrank(v, y)
    if "full" in raw:
        for name, subset in [
            ("text_only", d["text"]),
            ("with_sites", d["text"] | d["local"] | d["obs"]),
            ("with_edges", d["text"] | d["local"] | d["obs"] | d["edge"] | d["second"]),
        ]:
            counts["can_" + name] = int(np.any(y & subset))
            ranks["pool_" + name] = hitrank(raw["full"] * subset, y)
    assert (cohort == "hard") == hard
    return counts, ranks


def evaluate(tests):
    answers = indexed(jsondata("answers"))
    samples = indexed(table("sample.csv"), "key")
    old = indexed(table("exact_methods.csv"))
    rows = []
    metrics = []
    for repo in by(list(samples.values()), "repo"):
        for k, x, models in score_all(repo, tests):
            c, r = outcome(k, x, answers[k], models)
            base = dict(issue=k, repo=repo, split=samples[k]["split"])
            assert c["targets"] == int(old[k]["code_targets"]) and (
                r["logs"] if r["logs"] <= 30 else 0
            ) == int(old[k]["code_named"]), (
                k,
                c["targets"],
                r["logs"],
                old[k]["code_named"],
            )
            rows.append(dict(**base, **c))
            metrics.append(dict(**base, **r))
        print(repo, len(rows), flush=True)
    assert len(rows) == 3356
    write("retrieval.csv", rows)
    write("ranks.csv", metrics)


if __name__ == "__main__":
    if "--fit" in sys.argv:
        fit()
    if "--evaluate" in sys.argv:
        evaluate(COLUMNS)
