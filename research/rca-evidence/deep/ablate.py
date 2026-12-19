"""Exploratory follow-up to learning.py. Remove groups of terms, refit on dev only."""

import sys, json, math
from replay import BASE, records
from learning import features, CALLS, FLOW
from compare import display, paired, hit
from inputs import write, read

ALL = [*CALLS, *FLOW]


def configurations():
    core = [x for x in CALLS if x != "callee_all"]
    return {
        "location": ([], True, True, False),
        "calls": (CALLS, True, True, False),
        "onehop": (core, True, True, False),
        "incoming": (["caller"], True, True, False),
        "outgoing": ([t for t in core if t != "caller"], True, True, False),
        "any_call": (["all"], True, True, False),
        "preceding": (["nearest"], True, True, False),
        "method_edges": (core, False, True, False),
        "file_edges": (core, True, False, False),
        "local_flow": (["value", "guard", "flow", "typed_flow"], True, True, False),
        "all_flow": (FLOW, True, True, False),
        "onehop_flow": (
            [*core, "value", "guard", "flow", "typed_flow"],
            True,
            True,
            False,
        ),
        "return_args": (["returned", "param_caller", "argument"], True, True, False),
        "no_fields": (ALL, True, True, False),
        "fields": ([], True, True, True),
        "sources": (ALL, True, True, True),
    }


def allowed(name, base, terms, file, method, fields):
    if name in base:
        return True
    if fields and name.startswith("field_"):
        return True
    for level in [("file_" if file else ""), ("method_" if method else "")]:
        if (
            level
            and name.startswith(level)
            and name[len(level) :].removesuffix("_strength") in terms
        ):
            return True
    return False


def train():
    from sklearn.linear_model import LogisticRegression
    from sklearn.feature_extraction import DictVectorizer

    answers = {
        r["issue"]: {(i, b) for i, b, *_ in r["methods"]}
        for r in records(BASE, "answers")
    }
    X = []
    y = []
    base = set()
    for item in records(BASE, "features"):
        if item["split"] != "dev":
            continue
        for token, (a, b, c, d), _ in features(item):
            base.update(a)
            base.update(b)
            X.append({**a, **b, **c, **d})
            y.append(int(token in answers[item["issue"]]))
    vector = DictVectorizer()
    mat = vector.fit_transform(X)
    coeff = {}
    cols = vector.get_feature_names_out()
    for tag, config in configurations().items():
        use = [i for i, n in enumerate(cols) if allowed(n, base, *config)]
        clf = LogisticRegression(
            C=0.25, class_weight="balanced", solver="lbfgs", max_iter=1500, tol=1e-8
        ).fit(mat[:, use], y)
        assert clf.n_iter_[0] < 1500
        coeff[tag] = {n: float(v) for n, v in zip(cols[use], clf.coef_[0])}
        print(tag, len(use), file=sys.stderr, flush=True)
    (BASE / "ablations.json").write_text(
        json.dumps(coeff, sort_keys=True, indent=2) + "\n"
    )


def run():
    coeff = json.loads((BASE / "ablations.json").read_text())
    previous = {r["issue"]: r for r in read("learning.csv")}
    output = []
    for root in [BASE, BASE / "fresh"]:
        answers = {
            r["issue"]: {(i, b) for i, b, *_ in r["methods"]}
            for r in records(root, "answers")
        }
        for item in records(root, "features"):
            if item["split"] == "dev":
                continue
            k = item["issue"]
            terms = {
                key: {**a, **b, **c, **d} for key, (a, b, c, d), _ in features(item)
            }
            ref = answers[k] & terms.keys()
            row = {
                f: previous[k][f]
                for f in ("issue", "repo", "split", "direct", "reachable", "text")
            }
            for tag, weights in coeff.items():
                if not ref:
                    row[tag] = 0
                    continue
                scores = {
                    key: round(
                        math.fsum(weights.get(x, 0) * v for x, v in xs.items()), 9
                    )
                    for key, xs in terms.items()
                }
                target = max(scores[t] for t in ref)
                row[tag] = sum(v >= target for v in scores.values())
            for tag in ("location", "calls", "sources"):
                assert row[tag] == int(previous[k][tag]), (
                    k,
                    tag,
                    row[tag],
                    previous[k][tag],
                )
            output.append(row)
    write("ablation.csv", output)


def report():
    rows = read("ablation.csv")
    for split in ("all", "test", "fresh"):
        data = [r for r in rows if split == "all" or r["split"] == split]
        print(split)
        display(data, ["text", *configurations()], "location")
        print("onehop vs calls", paired(data, "onehop", "calls"))
        display(
            [r for r in data if not int(r["direct"])],
            ["text", "location", "onehop", "incoming", "outgoing", "local_flow"],
            "location",
        )
    for s in sorted(set(r["repo"] for r in rows)):
        data = [r for r in rows if r["repo"] == s]
        print(
            s,
            len(data),
            *[
                sum(hit(r, t) for r in data)
                for t in ["location", "onehop", "incoming", "outgoing", "sources"]
            ],
        )


if __name__ == "__main__":
    if "--fit" in sys.argv:
        train()
    if "--run" in sys.argv:
        run()
    report()
