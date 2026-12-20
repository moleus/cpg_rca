"""Reconcile paired coverage exports from the atlas directory, without Git mirrors."""

import argparse
import csv
from collections import defaultdict
from pathlib import Path

BASE = Path("whole/results/original")
PILOT = {"FLINK-1115", "FLINK-22820", "ZOOKEEPER-1319"}
MODES = (
    "values",
    "receiver",
    "wide",
    "log",
    "exact",
    "calls",
    "backcall",
    "bothcall",
    "deep_values",
    "deep_receiver",
    "deep_bothcall",
)


def rows(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def load(paths):
    cases, edits = {}, defaultdict(dict)
    for folder, prefix in paths:
        for r in rows(folder / (prefix + "cases.csv")):
            key = r["issue"]
            assert key not in cases, key
            cases[key] = r
        for t in rows(folder / (prefix + "targets.csv")):
            key, method = t["issue"], t["method"]
            assert method not in edits[key], key
            edits[key][method] = t
    assert edits.keys() == cases.keys()
    return cases, edits


def verify_row(r, labels):
    k = r["issue"]
    assert len(labels) == int(r["gold"]) == int(r["unique"]) == int(r["in_tree"]), k
    assert sum(int(t["expr"]) > 0 for t in labels.values()) == int(r["with_expr"])
    assert int(r["sourceInvocations"]) == sum(
        int(r[c])
        for c in ("siteSource", "siteOther", "siteUncertain", "unvisitedSites")
    ), k
    for t in labels.values():
        assert t["matches"] == t["in_tree"] == "1"
        for m in MODES[-3:]:
            d = int(t[m])
            assert int(t[m[5:]]) == (d if d <= 24 else -1), (k, m)
    off = [t for t in labels.values() if t["off_root"] == "1" and t["role"] == "0"]
    assert len(off) == int(r["off_mapped"]) == int(r["off_root"])
    for m in MODES:
        reached = [t for t in off if int(t[m]) > 0]
        best = min((int(t[m]) for t in reached), default=-1)
        assert len(reached) == int(r[m + "_targets"])
        assert sum(int(t["prior"]) for t in reached) == int(r[m + "_prior"])
        assert best == int(r[m + "_best"])
        before, through, pool = (
            int(r[m + s]) for s in ("_before", "_through", "_pool")
        )
        assert 0 <= before <= through <= pool <= int(r["pool"])
        assert len(reached) <= pool
        if reached:
            assert through - before >= sum(int(t[m]) == best for t in reached)
        else:
            assert before == through == 0


def verify_pair(left, right, old, new):
    for field in (
        "issue",
        "parent",
        "repo",
        "fix",
        "scope",
        "strict",
        "gold",
        "off_root",
        "pool",
        "parsed",
        "methods",
        "sourceInvocations",
        "syntax",
        "anchors",
        "stack",
        "logMethods",
        "frameMethods",
    ):
        assert left[field] == right[field], (left["issue"], field)
    assert old.keys() == new.keys()
    for name in old:
        for field in ("off_root", "role", "prior", "matches", "in_tree"):
            assert old[name][field] == new[name][field]
    verify_row(left, old)
    verify_row(right, new)
    assert right["before_unvisited"] == left["unvisitedSites"]
    check_rescued(right, "before_unvisited", "unvisitedSites", "recovered")
    for group in ("Source", "Other", "Uncertain"):
        difference = int(right["site" + group]) - int(left["site" + group])
        assert difference == int(right["recovered" + group]) >= 0


def check_rescued(r, before, after, count):
    rescued = int(r[count])
    assert rescued == int(r[before]) - int(r[after])
    assert rescued >= int(r["rescuedInMethod"]) >= 0
    assert int(r[after]) == int(r["stillAttached"]) + int(r["detached"])
    for fields in (
        ("fromInitializer", "fromOuter", "fromLhs"),
        ("recoveredSource", "recoveredOther", "recoveredUncertain"),
        ("recoveredNew", "recoveredInvocation"),
    ):
        assert sum(int(r[f]) for f in fields) == rescued


def change(pairs):
    before, after = zip(*pairs, strict=True)
    gain = sum(b > a for a, b in zip(before, after, strict=True))
    loss = sum(a > b for a, b in zip(before, after, strict=True))
    return f"{sum(before)}→{sum(after)} (+{gain}/−{loss})"


def summarize(name, keys, cases, labels):
    a, b = cases
    print(name, len(keys), "reports")
    for c in (
        "parsed",
        "methods",
        "nodes",
        "edges",
        "methodEdges",
        "sourceInvocations",
        "siteSource",
        "siteOther",
        "siteUncertain",
        "unvisitedSites",
        "logs",
        "frameCalls",
        "exactFrameNodes",
        "with_expr",
    ):
        print(
            c,
            *[sum(int(table[k][c]) for k in keys) for table in cases],
            "different",
            sum(a[k][c] != b[k][c] for k in keys),
        )
    for c in (
        "unattributedVariable",
        "unattributedInitializer",
        "recovered",
        "fromInitializer",
        "fromOuter",
        "fromLhs",
        "rescuedInMethod",
        "recoveredNew",
        "recoveredInvocation",
        "recoveredSource",
        "recoveredOther",
        "recoveredUncertain",
        "stillAttached",
        "detached",
    ):
        print(
            c,
            sum(int(b[k][c]) for k in keys),
            "in",
            sum(int(b[k][c]) > 0 for k in keys),
        )
    print("changed graph digests", sum(a[k]["digest"] != b[k]["digest"] for k in keys))
    methods = [
        (k, t) for k in keys for t, r in labels[0][k].items() if r["off_root"] == "1"
    ]
    print(len(methods), "eligible edited methods")
    print(
        "mode | reports | edits | worst ties | best ties | prior overlap | changed distances, best, pool, through"
    )
    for m in MODES:

        def paired(test, m=m):
            return change(tuple(test(tab[k], m) for tab in cases) for k in keys)

        reached = paired(lambda r, m: int(r[m + "_targets"]) > 0)
        edits = change(tuple(int(l[k][t][m]) > 0 for l in labels) for k, t in methods)
        worst = paired(lambda r, m: 0 < int(r[m + "_through"]) <= 10)
        best = paired(
            lambda r, m: int(r[m + "_targets"]) > 0 and int(r[m + "_before"]) < 10
        )
        overlap = paired(lambda r, m: int(r[m + "_prior"]) > 0)
        different = sum(labels[0][k][t][m] != labels[1][k][t][m] for k, t in methods)
        counts = [
            sum(a[k][m + s] != b[k][m + s] for k in keys)
            for s in ("_best", "_pool", "_through")
        ]
        print(m, reached, edits, worst, best, overlap, (different, *counts), sep=" | ")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--folder", type=Path, default=Path("whole/results/coverage"))
    parser.add_argument("--stage", choices=("pilot", "strict", "full"), default="full")
    args = parser.parse_args()
    checks = rows(args.folder / "controls.csv")
    assert len(checks) == 9
    assert {q["case"] for q in checks} == {
        "local",
        "field",
        "nested",
        "double",
        "assignment",
        "array",
        "unresolved",
        "shadow",
        "duplicate",
    }
    for q in checks:
        check_rescued(q, "before", "after", "recovered")
        assert int(q["after"]) == 0
    prior, original = load([(BASE, p + "-") for p in ("zookeeper", "flink")])
    after, revised = load([(args.folder, "")])
    census = rows(BASE / "census.csv")
    assert len(prior) == len(census) == 271
    assert [r["issue"] for r in census] == list(prior)
    assert sum(len(t) for t in original.values()) == 972
    assert sum(int(r["unvisitedSites"]) for r in prior.values()) == 87389
    strict = {k for k, r in prior.items() if r["strict"] == "1"}
    assert len(strict) == 60
    expected = {"pilot": PILOT, "strict": strict | PILOT, "full": set(prior)}[
        args.stage
    ]
    assert list(after) == [k for k in prior if k in expected]
    for r in census:
        k = r["issue"]
        if k in after:
            assert (
                r["regular_java"] == after[k]["parsed"]
                and r["parent"] == after[k]["parent"]
            )
            verify_pair(prior[k], after[k], original[k], revised[k])
    for name, group in (
        ("combined", list(after)),
        ("strict", sorted(strict & after.keys())),
    ):
        summarize(name, group, (prior, after), (original, revised))


if __name__ == "__main__":
    assert __debug__
    main()
