"""Reproduce the matched-window comparisons offline from published projections."""

import argparse
from collections import defaultdict
from pathlib import Path

from inference import paired, save
from verify import read


def coverage(row):
    e = row["errors"]
    pos = row["error_pos"]
    n = row["n"]
    return {
        "multi": n > 1,
        "mixed": 0 < e < n,
        "error_available": e > 0,
        "error_only": e == n,
        "no_error": e == 0,
        "after": 0 < pos < n,
        "both": 1 < pos < n,
        "clocked": row["clock_bracket"] == 1,
        "clocked_center": row["center_timed"] == 1,
        "long": 1 < pos < n and n > 3,
    }


def hit(r):
    return int(0 < r <= 10)


def value(row, view):
    if view == "uniform_three":
        return row["triple_hits"] / (row["n"] - 2)
    if view == "uniform":
        return row["single_hits"] / row["n"]
    if view == "uniform_error":
        return row["error_hits"] / row["errors"]
    if view == "uniform_other":
        return (row["single_hits"] - row["error_hits"]) / (row["n"] - row["errors"])
    return hit(row[view])


def template(rows):
    for group, views in [
        (
            "both",
            [
                ("left", "right"),
                ("error", "left"),
                ("error", "right"),
                ("error", "three"),
                ("three", "all"),
            ],
        ),
        ("clocked", [("left", "right"), ("error", "three")]),
        (
            "multi",
            [("first", "all"), ("last", "all"), ("uniform", "all"), ("first", "last")],
        ),
        ("mixed", [("uniform_error", "uniform_other"), ("only_errors", "all")]),
        ("after", [("prefix", "all")]),
        (
            "both",
            [
                ("first_three", "three"),
                ("last_three", "three"),
                ("uniform_three", "three"),
            ],
        ),
        (
            "long",
            [
                ("first_three", "three"),
                ("last_three", "three"),
                ("uniform_three", "three"),
            ],
        ),
        (
            "clocked_center",
            [("error", "three"), ("left", "right"), ("uniform_three", "three")],
        ),
    ]:
        cases = [r for r in rows.values() if coverage(r)[group]]
        for a, b in views:
            before_after = [(r["repo"], value(r, a), value(r, b)) for r in cases]
            yield {
                "group": group,
                "reference": a,
                "comparison": b,
                **paired(before_after),
            }


def graph(cases, windows):
    for wave in ("ninth", "tenth", "pooled"):
        for group, mode in [
            ("multi", "first"),
            ("mixed", "error"),
            ("error_available", "error"),
            ("no_error", "error"),
            ("after", "prefix"),
        ]:
            keys = [
                key
                for key, r in cases.items()
                if key in windows
                and (r["wave"] == wave or wave == "pooled")
                and coverage(r)[group]
            ]
            for stack in (1, 0):
                for metric in ("roots", "targets", "top10"):
                    pairs = []
                    for key in keys:
                        a = windows[key][mode, stack]
                        b = windows[key]["template", stack]
                        pairs.append(
                            (
                                cases[key]["repo"],
                                int(int(a[metric]) > 0),
                                int(int(b[metric]) > 0),
                            )
                        )
                    if pairs:
                        yield {
                            "wave": wave,
                            "group": group,
                            "reference": mode,
                            "comparison": "template",
                            "stack": stack,
                            "metric": metric,
                            **paired(pairs),
                        }


def collect(scratch):
    folder = Path("results")
    lines = folder / "context-lines.csv"
    if scratch:
        raw = [
            {"wave": wave, **r}
            for wave in ("ninth", "tenth")
            for f in sorted((scratch / wave).glob("*.csv"))
            for r in read(f)
        ]
        assert len(raw) == 395 and len({r["issue"] for r in raw}) == 395
        save(lines, sorted(raw, key=lambda r: (r["wave"], r["issue"])))
    source = read(lines)
    assert len(source) == 395
    cases = {}
    windows = defaultdict(dict)
    for wave, count, primary in [("ninth", 215, 32), ("tenth", 180, 41)]:
        path = folder / wave
        capture = {r["issue"]: r for r in read(path / "capture.csv")}
        assert len(capture) == count
        anchors = {
            r["issue"] for r in read(path / "eligibility.csv") if int(r["primary"])
        }
        assert len(anchors) == primary
        for row in source:
            if row["wave"] != wave:
                continue
            k = row["issue"]
            assert k not in cases
            ref = capture[k]
            assert row["repo"] == ref["repo"]
            r = {
                c: (v if c in ("issue", "repo", "wave") else int(v))
                for c, v in row.items()
            }
            for a, b in [
                ("first", "first_rank"),
                ("n", "logs"),
                ("errors", "errors"),
                ("all", "template_rank"),
                ("only_errors", "error_rank"),
            ]:
                assert r[a] == int(ref[b]), (k, a)
            r["clock_bracket"] = int(ref["clock_bracket"])
            r["prefix"] = int(ref["prefix_rank"])
            assert 0 <= r["error_hits"] <= r["errors"] <= r["n"]
            assert 0 <= r["single_hits"] - r["error_hits"] <= r["n"] - r["errors"]
            assert (
                bool(r["errors"]) == bool(r["error_pos"])
                and 0 <= r["error_pos"] <= r["n"]
            )
            groups = coverage(r)
            assert groups["both"] == bool(int(ref["bracket"]))
            assert groups["after"] == bool(int(ref["after"]))
            assert r["center_timed"] <= r["clock_bracket"]
            if groups["both"]:
                assert hit(r["three"]) <= r["triple_hits"] <= r["n"] - 2
                if r["n"] == 3:
                    assert r["all"] == r["first_three"] == r["three"] == r["last_three"]
                if r["error_pos"] == 2:
                    assert r["three"] == r["first_three"]
                if r["error_pos"] == r["n"] - 1:
                    assert r["three"] == r["last_three"]
            else:
                assert r["triple_hits"] == r["first_three"] == r["last_three"] == 0
                assert not any(r[k] for k in ("left", "right", "three"))
            if not groups["multi"]:
                assert r["first"] == r["last"] == r["all"]
                assert r["single_hits"] == hit(r["all"])
            if groups["error_only"]:
                assert r["only_errors"] == r["all"]
            if r["errors"] == 1:
                assert r["error"] == r["only_errors"]
            cases[k] = r
        for r in read(path / "window-ranks.csv"):
            k = r["issue"]
            assert k in anchors and cases[k]["repo"] == r["repo"]
            index = r["mode"], int(r["stack"])
            assert index not in windows[k]
            assert int(r["top10"]) == hit(int(r["distance"]))
            windows[k][index] = r
        for k in anchors:
            assert len(windows[k]) == 11
            for flag in (1, 0):
                views = windows[k]
                g = coverage(cases[k])
                for identical, arm in [
                    (not g["multi"], "first"),
                    (not g["after"], "prefix"),
                    (g["error_only"], "error"),
                ]:
                    if identical:
                        for col in ("roots", "targets", "reached", "distance"):
                            assert views[arm, flag][col] == views["template", flag][col]
                if g["no_error"]:
                    assert int(views["error", 0]["roots"]) == 0
    assert (
        len(cases) == 395
        and len(windows) == 73
        and sum(r["n"] for r in cases.values()) == 3783
    )
    return cases, windows


def run(scratch):
    cases, windows = collect(scratch)
    for name, rows in [
        ("context-direct", list(template(cases))),
        ("context-graph", list(graph(cases, windows))),
    ]:
        path = Path("results") / (name + ".csv")
        if scratch:
            save(path, rows)
        assert read(path) == [{k: str(v) for k, v in r.items()} for r in rows]
        print(name, len(rows), "checked")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--scratch", type=Path)
    run(parser.parse_args().scratch)
