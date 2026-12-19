"""One pre-specified replication question. Remainder descriptive."""

import sys
from bootstrap import TMP, repos, inputs
import compare, study


def load_views(tag="views"):
    return compare.lexical([TMP / (tag + "-" + r + ".tsv") for r in repos])


def run():
    views = load_views()
    assert set(views) == {c["key"] for c in inputs.cases()}
    study.run("fresh", views)
    data = {x["issue"]: x for x in inputs.read("cases.csv")}
    counts = {x["issue"]: x for x in inputs.read("event_counts.csv")}
    rows = []
    for c in inputs.cases():
        key = c["key"]
        paths = {p: i for i, p in enumerate(inputs.tree(c))}
        import json

        gold = {paths[p] for p in json.loads(data[key]["paths"])}
        rows.append(
            dict(
                **counts[key],
                candidates=len(paths),
                changed=len(gold),
                **{
                    mode: compare.first(rank, gold)
                    for mode, rank in views[key].items()
                    if mode not in ("opened", "before", "timed", "severe")
                },
                most_severe=compare.first(views[key]["severe"], gold),
            )
        )
    inputs.write("observations.csv", rows)


def summary():
    files = inputs.read("files_fresh.csv")
    assert len(files) == 1114
    print("PRIMARY")
    compare.display(files, ["bm25", "caller"], "bm25")
    print("Secondary")
    for repo in repos:
        print(repo)
        compare.display(
            [x for x in files if x["repo"] == repo],
            ["bm25", "caller", "anchor", "flow", "nearest"],
            "bm25",
        )
    compare.display(
        files,
        ["bm25", "caller", "anchor", "flow", "nearest", "extended", "wider"],
        "anchor",
    )
    views = inputs.read("observations.csv")
    assert {x["issue"]: x["bm25"] for x in files} == {
        x["issue"]: x["full"] for x in views
    }
    compare.display(
        views,
        [
            "full",
            "body",
            "header",
            "cls",
            "masked",
            "first",
            "last",
            "most_severe",
            "error_only",
        ],
        "full",
    )
    study.summarize("fresh")


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    summary()
