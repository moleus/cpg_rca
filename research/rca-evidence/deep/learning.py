"""Exploratory method re-ranking on the identical lexical candidates. LEARNING.md."""

from collections import defaultdict
import json, sys, math, random
from replay import BASE, records
from study import choose
from compare import display, hit, paired
from inputs import write, read

MODES = ["text", "location", "calls", "sources"]
CALLS = "caller all nearest typed_nearest adjacent callee_all".split()
FLOW = "flow typed_flow value guard argument other_argument param_caller returned catch exit state".split()
DRAWS = 99


def features(item):
    file_scores = {mode: dict(d) for mode, d in item["files"].items()}
    text = {
        mode: {(i, b): r for i, b, r in vals} for mode, vals in item["methods"].items()
    }
    methods, files = choose(item["sites"])
    pool = set(methods["anchor"])
    for vals in text.values():
        pool.update(vals)
    fields = {
        name: {(f, b): v for f, b, v in vals} for name, vals in item["fields"].items()
    }

    def proximity(key):
        f, b = key
        return max(
            (
                1 / (1 + abs(b - start) / 1000)
                for i, start in methods["anchor"]
                if i == f
            ),
            default=0,
        )

    def score(tag, value, group):
        if value > 0:
            group[tag] = 1.0
            group[tag + "_strength"] = math.log1p(value)

    def record(tag, r, group):
        if r:
            group[tag] = 1.0
            group[tag + "_inv"] = 1 / r
            group[tag + "_log"] = math.log(31 / r)

    for k in sorted(pool):
        a, b, c, d = {}, {}, {}, {}
        for name, vals in text.items():
            dest = b if name == "within" else a
            record("method_" + name, vals.get(k, 0), dest)
        for name, vals in file_scores.items():
            record("file_" + name, vals.get(k[0], 0), a)
        score("site", methods["anchor"][k], b)
        score("same_file", files["anchor"][k[0]], b)
        b["near_site"] = proximity(k)
        for tags, dest in [(CALLS, c), (FLOW, d)]:
            for tag in tags:
                score("method_" + tag, methods[tag][k], dest)
                score("file_" + tag, files[tag][k[0]], dest)
        for tag, vals in fields.items():
            score("field_" + tag, vals.get(k, 0), d)
        bucket = (
            int(k[0] in files["anchor"]),
            int(0 < text["named"].get(k, 0) <= 10),
            int(k in methods["anchor"]),
        )
        yield k, (a, b, c, d), bucket


def fit():
    import sklearn
    from sklearn.linear_model import LogisticRegression
    from sklearn.feature_extraction import DictVectorizer

    gold = {
        r["issue"]: {(i, b) for i, b, *_ in r["methods"]}
        for r in records(BASE, "answers")
    }
    y = []
    X = []
    tickets = []
    for item in records(BASE, "features"):
        if item["split"] != "dev":
            continue
        k = item["issue"]
        tickets.append(k)
        for token, groups, _ in features(item):
            y.append(int(token in gold[k]))
            X.append(groups)
    assert len(tickets) == 1296
    models = {}
    for i, tag in enumerate(MODES, 1):
        vector = DictVectorizer()
        mat = vector.fit_transform(
            {f: v for group in x[:i] for f, v in group.items()} for x in X
        )
        clf = LogisticRegression(
            C=0.25, class_weight="balanced", solver="lbfgs", max_iter=1500, tol=1e-8
        ).fit(mat, y)
        assert clf.n_iter_[0] < 1500
        models[tag] = {
            x: float(w) for x, w in zip(vector.get_feature_names_out(), clf.coef_[0])
        }
    # A per-model constant intercept cancels in each comparison.
    (BASE / "coefficients.json").write_text(
        json.dumps(
            dict(
                sklearn=sklearn.__version__,
                tickets=len(tickets),
                candidates=len(y),
                positive=sum(y),
                models=models,
            ),
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )


def dot(weights, rows):
    return math.fsum(weights.get(k, 0) * v for group in rows for k, v in group.items())


def evaluate(item, models):
    pool = list(features(item))
    predictions = {t: {} for t in MODES}
    strata = defaultdict(list)
    left = {}
    right = {}
    for k, parts, z in pool:
        for i, t in enumerate(MODES, 1):
            predictions[t][k] = round(dot(models[t], parts[:i]), 9)
        strata[z].append(k)
        left[k] = dot(models["sources"], parts[:2])
        right[k] = dot(models["sources"], parts[2:])
    return predictions, strata, left, right


def run(draws=DRAWS):
    models = json.loads((BASE / "coefficients.json").read_text())["models"]
    rows = []
    null = []
    for root in [BASE, BASE / "fresh"]:
        answers = {r["issue"]: r for r in records(root, "answers")}
        for item in records(root, "features"):
            if item["split"] == "dev":
                continue
            k = item["issue"]
            predicted, bins, left, right = evaluate(item, models)
            truth = {(i, b) for i, b, *_ in answers[k]["methods"]}

            def outcome(scores):
                # Signed logits are valid ranking scores even when below zero.
                if not truth & scores.keys():
                    return 0
                best = max(scores[x] for x in truth & scores.keys())
                return sum(v >= best for v in scores.values())

            direct = int(any(tuple(r["anchor"]) in truth for r in item["sites"]))
            rec = dict(
                issue=k,
                repo=item["repo"],
                split=item["split"],
                direct=direct,
                candidates=len(left),
                reachable=int(bool(left.keys() & truth)),
            )
            ranks = {name: outcome(vals) for name, vals in predicted.items()}
            rows.append({**rec, **ranks})
            rng = random.Random("rerank-1:" + k)
            # Shuffle all graph contributions jointly across compatible candidates.
            values = {z: [right[x] for x in group] for z, group in bins.items()}
            simul = {}
            if not truth & left.keys() or all(
                len(set(vals)) <= 1 for vals in values.values()
            ):
                simul = {"p" + str(j): ranks["sources"] for j in range(draws)}
            else:
                for j in range(draws):
                    score = {}
                    for z, tokens in bins.items():
                        b = values[z]
                        rng.shuffle(b)
                        score.update(
                            (pos, round(left[pos] + v, 9)) for pos, v in zip(tokens, b)
                        )
                    simul["p" + str(j)] = outcome(score)
            null.append(dict(issue=k, split=item["split"], **simul))
    write("learning.csv", rows)
    write("learning_null.csv", null)


def report():
    rows = read("learning.csv")
    null = read("learning_null.csv")
    assert len(rows) == len(null) == 2060
    for split in ("all", "test", "fresh"):
        data = [r for r in rows if split == "all" or r["split"] == split]
        print(
            split,
            "possible",
            sum(int(r["reachable"]) for r in data),
            "pool",
            sum(int(r["candidates"]) for r in data),
        )
        display(data, MODES, "location")
        print("sources vs calls", paired(data, "sources", "calls"))
        display([r for r in data if not int(r["direct"])], MODES, "location")
        sample = [r for r in null if split == "all" or r["split"] == split]
        sims = [sum(hit(r, "p" + str(i)) for r in sample) for i in range(DRAWS)]
        true = sum(hit(r, "sources") for r in data)
        print(
            "permuted contributions observed/min/mean/max/upper tail",
            true,
            min(sims),
            round(sum(sims) / len(sims), 3),
            max(sims),
            (1 + sum(s >= true for s in sims)) / (1 + len(sims)),
        )
    for repo in sorted({r["repo"] for r in rows}):
        sub = [r for r in rows if r["repo"] == repo]
        print(repo, len(sub), *[sum(hit(r, m) for r in sub) for m in MODES])


if __name__ == "__main__":
    if "--fit" in sys.argv:
        fit()
    if "--run" in sys.argv:
        run()
    report()
