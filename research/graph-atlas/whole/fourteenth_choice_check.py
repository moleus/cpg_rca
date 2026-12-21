"""Reconstruct worst ranks over the entire published fourteenth pool without fitting."""

import csv
import re
from collections import Counter, defaultdict

import choice
import numpy as np
from source import prod
from threadpoolctl import threadpool_limits


def table(path, sep=","):
    with path.open(encoding="utf-8") as stream:
        return list(csv.DictReader(stream, delimiter=sep))


def main():
    result = choice.ROOT / "choice/fourteenth"
    catalog = choice.catalog("fourteenth")
    weights = defaultdict(dict)
    for r in table(result / "coefficients.csv"):
        key, feature = r["model"], r["feature"]
        assert feature not in weights[key]
        weights[key][feature] = float(r["weight"])
    assert set(weights) == {"context", "flow"}
    published = table(result / "cases.csv")
    cases = {r["issue"]: r for r in published}
    assert cases.keys() == catalog.keys() and len(published) == len(cases)
    top = {}
    for r in table(result / "top.tsv", "\t"):
        k = r["issue"], r["model"], r["id"]
        assert k not in top
        top[k] = r
    n_top = len(top)
    counts = Counter()
    seen = set()
    for ref, rows, prior, x, labels, fields, cut in choice.stream(
        "fourteenth", catalog, False
    ):
        key = ref["issue"]
        assert key not in seen
        seen.add(key)
        for row in rows:
            path = row[2].rsplit(":", 1)[0]
            is_it = "/src/it/" in "/" + path
            assert int(row[3]) == int(
                prod(path)
                and not is_it
                and not re.search(r"(?:^|/)tck\d*/src/java/", path)
            )
            counts["src_it"] += is_it
            counts["newly_nonproduction"] += is_it and prod(path)
            counts["methods"] += 1
            counts["unmatched"] += row[1].startswith("u")
        for model in ("initialized", "context", "flow"):
            if model == "initialized":
                scores = prior
            else:
                subset = fields[:cut] if model == "context" else fields
                assert tuple(weights[model]) == tuple(subset)
                scores = x[:, : len(subset)] @ np.array(list(weights[model].values()))
            assert np.isfinite(scores).all()
            # Each score gets the final position in its own tie block.
            levels, freq = np.unique(scores, return_counts=True)
            ends = np.cumsum(freq[::-1])[::-1]
            ranks = ends[np.searchsorted(levels, scores)]
            best = min(ranks[labels], default=0)
            assert int(cases[key][model]) == best, (key, model)
            for i in np.flatnonzero(ranks <= 10):
                out = top.pop((key, model, rows[i][1]))
                assert out["method"] == rows[i][2]
                assert int(out["target"]) == int(labels[i])
                assert int(out["rank"]) == ranks[i]
                assert float(out["score"]) == scores[i]
                assert all(float(out[f]) == x[i, j] for j, f in enumerate(fields))
    assert seen == catalog.keys() and not top
    print(len(seen), "reports,", n_top, "Top 10 rows,", dict(counts))


if __name__ == "__main__":
    with threadpool_limits(1):
        main()
