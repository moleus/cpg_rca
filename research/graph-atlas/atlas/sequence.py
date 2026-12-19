import csv
from collections import Counter
from .report import by_key, read, save


def audit(fifth=False):
    history = []
    cohorts = [
        ("reserve", ["systems", "storage"], "producers"),
        ("next", ["batch", "services"], "mixed"),
        ("fourth", ["dataapps", "frameworks"], "state"),
    ]
    title = "sequence"
    if fifth:
        cohorts.append(("fifth", ["content", "infra", "related"], "selective"))
        title = "through-five"
    owners = {}
    for dataset, waves, primary in cohorts:
        with open(dataset + "-reviews.csv") as f:
            labels = {r["issue"]: r["hypothesis"] for r in csv.DictReader(f)}
        overlap = by_key(dataset + "-overlap")
        stage = {
            r["issue"]: r
            for w in waves
            for r in read("stages-" + w)
            if int(r["strict"])
        }
        audit = (
            stage
            if dataset == "reserve"
            else by_key(
                {
                    "next": "handoff-audit",
                    "fourth": "gaps-audit",
                    "fifth": "values-audit",
                }[dataset]
            )
        )
        assert stage.keys() == labels.keys() == audit.keys()
        for k, r in stage.items():
            a = audit[k]
            if dataset == "fifth" and not int(a["clean"]):
                continue
            assert owners.setdefault(r["repo"], dataset) == dataset
            assert not any(overlap[k][x] for x in ["raw", "source", "words"])
            history.append(
                dict(
                    issue=k,
                    repo=r["repo"],
                    dataset=dataset,
                    model=primary,
                    hypothesis=labels[k],
                    outside=int(r["outside"]),
                    retrieved=int(a["retrieved"]),
                    complete=int(a.get("complete", r["complete_pool"])),
                    hit=int(a[primary]),
                    substantive=int(a.get("substantive", r["substantive_display"])),
                )
            )
    summarize(title, history)


def summarize(title, history):
    assert len(history) == len({r["issue"] for r in history})
    assert all(
        r["substantive"] <= r["hit"] <= r["retrieved"]
        and r["complete"] <= r["retrieved"]
        for r in history
    )
    save(title, history)
    out = []

    def group(level, name, rows):
        c = Counter(
            "hit" if r["hit"] else "rank" if r["retrieved"] else "missing" for r in rows
        )
        out.append(
            dict(
                level=level,
                group=name,
                n=len(rows),
                projects=len({r["repo"] for r in rows}),
                required=(4 * len(rows) + 4) // 5,
                **{s: c[s] for s in ("missing", "rank", "hit")},
                **{s: sum(r[s] for r in rows) for s in ("substantive", "complete")},
            )
        )

    group("primary", "all", history)
    group("sensitivity", "outside", [r for r in history if r["outside"]])
    for field in ("dataset", "hypothesis", "repo"):
        for name in sorted({r[field] for r in history}):
            group(field, name, [r for r in history if r[field] == name])
    save(title + "-summary", out)


if __name__ == "__main__":
    import sys

    audit("fifth" in sys.argv)
