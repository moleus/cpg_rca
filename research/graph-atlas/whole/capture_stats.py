"""Summarize observation windows and template controls, without the archived ticket text."""

import argparse
from pathlib import Path
from statistics import median

from inference import paired, save
from verify import read

views = ["template", "first", "error", "prefix", "uncut"]


def run(folder, scratch=None):
    if scratch:
        records = [r for f in sorted(scratch.glob("*.csv")) for r in read(f)]
        save(folder / "capture.csv", sorted(records, key=lambda r: r["issue"]))
    rows = read(folder / "capture.csv")
    meta = {r["issue"]: r for r in read(folder / "alignment.csv")}
    selection = {r["issue"]: r for r in read(folder / "eligibility.csv")}
    assert len(rows) == len(meta) == (180 if folder.name == "tenth" else 215)
    assert {r["issue"] for r in rows} == meta.keys() == selection.keys()
    for r in rows:
        k = r["issue"]
        for col in r.keys() - {"issue", "repo"}:
            r[col] = int(r[col])
            assert r[col] >= 0
        assert r["repo"] == meta[k]["repo"] == selection[k]["repo"]
        assert r["template_methods"] == int(meta[k]["logger"])
        assert (0 < r["template_rank"] <= 10) == (selection[k]["scope"] == "logger")
        assert 0 < r["logs"] and r["logs"] >= max(r["errors"], r["timed"], r["clipped"])
        assert bool(r["clipped"]) == bool(r["removed"])
        assert r["clock_bracket"] <= r["bracket"] == r["before"] * r["after"]
        assert not r["bracket"] or r["logs"] >= 3
        assert not r["frame_bracket"] or r["logs"] >= 2
        for v in views:
            assert r[v + "_rank"] <= r[v + "_methods"]
            if v != "uncut":
                assert not r[v + "_new"]
        assert r["uncut_methods"] >= r["template_methods"]
        if not r["clipped"]:
            assert not r["uncut_changed"]
        if not r["errors"]:
            assert not r["error_methods"] and not r["prefix_changed"]
    summarize(folder, rows, meta, selection)
    print(folder, len(rows), "checked template controls")
    return rows, meta, selection


def summarize(folder, rows, meta, selection):
    summary, effects, windows = [], [], []
    for label, sample in [
        ("intake", rows),
        ("with_error", [r for r in rows if r["errors"]]),
        ("with_frames", [r for r in rows if int(meta[r["issue"]]["frames"])]),
        ("primary", [r for r in rows if int(selection[r["issue"]]["primary"])]),
        *[
            (repo, [r for r in rows if r["repo"] == repo])
            for repo in sorted({r["repo"] for r in rows})
        ],
    ]:
        d = {
            "group": label,
            "n": len(sample),
            "projects": len({r["repo"] for r in sample}),
            "median_logs": median(r["logs"] for r in sample),
            "single": sum(r["logs"] == 1 for r in sample),
            "three": sum(r["logs"] >= 3 for r in sample),
        }
        for col in [
            "logs",
            "errors",
            "timed",
            "before",
            "after",
            "bracket",
            "clock_bracket",
            "frame_bracket",
            "compressed",
            "late",
            "clipped",
            "removed",
        ]:
            d[col] = sum(r[col] for r in sample)
            d["cases_" + col] = sum(r[col] > 0 for r in sample)
        for v in views:
            d[v + "_found"] = sum(r[v + "_methods"] > 0 for r in sample)
            d[v + "_changed"] = sum(r[v + "_changed"] for r in sample)
            d[v + "_hits"] = sum(0 < r[v + "_rank"] <= 10 for r in sample)
        summary.append(d)
        if label not in ("intake", "with_error", "with_frames", "primary"):
            continue
        for metric in ("single", "three", "bracket", "clock_bracket", "frame_bracket"):

            def value(r, metric=metric):
                if metric == "single":
                    return r["logs"] == 1
                if metric == "three":
                    return r["logs"] >= 3
                return r[metric]

            stats = paired([(r["repo"], 0, int(value(r))) for r in sample])
            windows.append(
                dict(
                    group=label,
                    measure=metric,
                    **{
                        k: stats[k]
                        for k in (
                            "n",
                            "projects",
                            "after",
                            "delta",
                            "macro",
                            "lower",
                            "upper",
                            "omit_min",
                            "omit_max",
                        )
                    },
                )
            )
        for v in views[1:]:
            for col in ("methods", "rank"):

                def outcome(r, v, col=col):
                    x = r[v + "_" + col]
                    return int(x > 0 if col == "methods" else 0 < x <= 10)

                effects.append(
                    dict(
                        group=label,
                        view=v,
                        metric=col,
                        **paired(
                            [
                                (r["repo"], outcome(r, "template"), outcome(r, v))
                                for r in sample
                            ]
                        ),
                    )
                )
    save(folder / "capture-summary.csv", summary)
    save(folder / "capture-coverage.csv", windows)
    save(folder / "capture-diff.csv", effects)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--scratch", type=Path)
    opt = p.parse_args()
    rows, meta, selection = [], {}, {}
    for wave in ("ninth", "tenth"):
        r, m, q = run(
            Path("results") / wave, opt.scratch / wave if opt.scratch else None
        )
        assert not set(meta).intersection(m)
        rows.extend(r)
        meta.update(m)
        selection.update(q)
    assert len({r["repo"] for r in rows}) == 19
    summarize(Path("results"), rows, meta, selection)
