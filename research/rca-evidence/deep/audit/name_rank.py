"""Frozen pool and logistic model from learning.py. See NAMES_PLAN.md."""

import gzip
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from compare import display, hit, paired
from inputs import read, write
from learning import BASE, dot, features, records

OUT = Path(__file__).resolve().parent
GROUPS = ("candidate_method", "candidate_file", "site_method", "site_file")
TESTS = ("type", "name", "paren", "pair")
TAGS = ("location", "calls", "location8", "location32", "calls32")


def expand(pairs):
    out = {}
    for i, score in pairs:
        assert 0 <= i < 16 and score > 0 and math.isfinite(score)
        group, kind = divmod(i, 4)
        key = "literal_" + GROUPS[group] + "_" + TESTS[kind]
        out[key] = 1.0
        out[key + "_strength"] = math.log1p(score)
    return out


def batches(fresh, dev):
    root = BASE / "fresh" if fresh else BASE
    prefix = "fresh" if fresh else "original"
    with gzip.open(OUT / (prefix + "_names.jsonl.gz"), "rt") as stream:
        for item, raw in zip(records(root, "features"), stream, strict=True):
            if (item["split"] == "dev") != dev:
                continue
            issue, n, values = json.loads(raw)
            assert issue == item["issue"]
            extra = {(f, m): expand(names) for f, m, *names in values}
            pool = {
                k: (a, b, c, extra.get(k, {})) for k, (a, b, c, _), _ in features(item)
            }
            assert (
                len(pool) == n
                and len(extra) == len(values)
                and extra.keys() <= pool.keys()
            )
            yield item, pool


def train():
    import sklearn
    from sklearn.feature_extraction import DictVectorizer
    from sklearn.linear_model import LogisticRegression

    dev = {r["key"] for r in read(BASE / "sample.csv") if r["split"] == "dev"}
    truth = {
        r["issue"]: {(f, m) for f, m, *_ in r["methods"]}
        for r in records(BASE, "answers")
        if r["issue"] in dev
    }
    assert len(dev) == len(truth) == 1296
    y = []
    loc = set()
    seen = set()

    def examples():
        for item, pool in batches(False, True):
            k = item["issue"]
            seen.add(k)
            for key, (a, b, c, extra) in pool.items():
                y.append(int(key in truth[k]))
                loc.update(a)
                loc.update(b)
                yield {**a, **b, **c, **extra}

    vector = DictVectorizer()
    matrix = vector.fit_transform(examples())
    assert seen == dev
    columns = vector.get_feature_names_out()
    saved = json.loads((BASE / "coefficients.json").read_text())
    assert (saved["candidates"], saved["positive"]) == (len(y), sum(y))
    assert loc == set(saved["models"]["location"])
    assert set(columns) == set(saved["models"]["calls"]) | {
        k for k in columns if k.startswith("literal_")
    }
    models = {}
    for tag in TAGS[2:]:

        def include(name, tag=tag):
            if name.startswith("literal_"):
                return tag != "location8" or name.startswith(
                    "literal_candidate_method_"
                )
            return tag == "calls32" or name in loc

        keep = [i for i, name in enumerate(columns) if include(name)]
        expected = saved["models"]["calls" if tag == "calls32" else "location"]
        assert len(keep) == len(expected) + (8 if tag == "location8" else 32)
        clf = LogisticRegression(
            C=0.25, class_weight="balanced", solver="lbfgs", max_iter=1500, tol=1e-8
        ).fit(matrix[:, keep], y)
        assert clf.n_iter_[0] < 1500
        models[tag] = {
            x: float(w) for x, w in zip(columns[keep], clf.coef_[0], strict=True)
        }
        print("fit", tag, len(keep), flush=True)
    result = {
        "sklearn": sklearn.__version__,
        "tickets": len(seen),
        "candidates": len(y),
        "positive": sum(y),
        "models": models,
    }
    (OUT / "names_coefficients.json").write_text(
        json.dumps(result, sort_keys=True, indent=2) + "\n"
    )


def rank(scores, answer):
    if not scores.keys() & answer:
        return 0
    best = max(scores[k] for k in answer & scores.keys())
    return sum(v >= best for v in scores.values())


def run():
    models = json.loads((BASE / "coefficients.json").read_text())["models"]
    models.update(json.loads((OUT / "names_coefficients.json").read_text())["models"])
    previous = {r["issue"]: r for r in read(BASE / "learning.csv")}
    rows = []
    for fresh in (False, True):
        root = BASE / "fresh" if fresh else BASE
        truth = {
            r["issue"]: {(f, m) for f, m, *_ in r["methods"]}
            for r in records(root, "answers")
        }
        for item, pool in batches(fresh, False):
            k = item["issue"]
            scores = {
                tag: {
                    key: round(dot(models[tag], parts), 9)
                    for key, parts in pool.items()
                }
                for tag in TAGS
            }
            frozen = previous[k]
            row = {
                f: frozen[f]
                for f in ("issue", "repo", "split", "candidates", "direct", "reachable")
            }
            row["has_site"] = int(bool(item["sites"]))
            assert int(row["candidates"]) == len(pool)
            assert int(row["reachable"]) == bool(pool.keys() & truth[k])
            for tag in TAGS:
                row[tag] = rank(scores[tag], truth[k])
            assert all(row[tag] == int(frozen[tag]) for tag in TAGS[:2]), k
            rows.append(row)
    assert len(rows) == len(previous) == 2060
    write(OUT / "names.csv", rows)


def summary():
    data = read(OUT / "names.csv")
    assert len(data) == 2060
    for split in ("all", "test", "fresh"):
        rows = [r for r in data if split == "all" or r["split"] == split]
        print(split)
        display(rows, TAGS, "location32")
        print("calls32 vs original calls", paired(rows, "calls32", "calls"))
        print("original calls vs location8", paired(rows, "calls", "location8"))
        print("vs location")
        display(rows, TAGS, "location")
        clean = [r for r in rows if not int(r["direct"])]
        print("no edits to printing methods")
        display(clean, TAGS, "location32")
    no_sites = [r for r in data if not int(r["has_site"])]
    print(
        "no sites (post hoc)",
        len(no_sites),
        "calls32 vs location32",
        paired(no_sites, "calls32", "location32"),
    )
    print("repo n", *TAGS, "calls32_vs_location32_win_loss_p")
    for repo in sorted({r["repo"] for r in data}):
        rows = [r for r in data if r["repo"] == repo]
        print(
            repo,
            len(rows),
            *[sum(hit(r, tag) for r in rows) for tag in TAGS],
            *paired(rows, "calls32", "location32"),
        )


if __name__ == "__main__":
    if "--fit" in sys.argv:
        train()
    if "--run" in sys.argv:
        run()
    if "--run" in sys.argv or "--fit" not in sys.argv:
        summary()
