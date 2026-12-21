"""Reconcile parsed variable declarations and observed value chains in full graphs."""

import gzip
import hashlib
import json
import os
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

from . import coverage_replay as coverage
from .ninth import dest, expected, wave
from .ninth_score import read_inputs

classes = Path(os.environ["WHOLE_CLASSES"])
output = dest / "variable-census"
scopes = ("local", "parameter", "field")
kinds = ("local", "parameter", "static", "instance", "other")
states = ("syntax", "unbound", "ambiguous", "missing", "mapped")
columns = [
    "varSyntax",
    "varRepeatedSyntax",
    *[f"var_{scope}_{state}" for scope in scopes for state in states],
    *[f"varMapped_{kind}" for kind in kinds],
    *[f"varExtra_{kind}" for kind in kinds[:-1]],
    *[f"varAccess_{kind}_{op}" for kind in kinds for op in ("read", "write")],
    "varUnbound_read",
    "varUnbound_write",
]


def build():
    coverage.build(classes)
    main = classes / "Whole.java"
    child = classes / "Coverage.java"
    base = main.read_text()
    overlay = Path("whole/Coverage.java").read_text()
    assert base.count("new Coverage(") == overlay.count("final class Coverage") == 1
    main.write_text(base.replace("new Coverage(", "new VariableCoverage("))
    child.write_text(overlay.replace("final class Coverage", "class Coverage"))
    subprocess.run(
        [
            "java",
            "-m",
            "jdk.compiler/com.sun.tools.javac.Main",
            "-proc:none",
            "-cp",
            classes,
            "-d",
            classes,
            main,
            child,
            "whole/VariableCoverage.java",
            "whole/LoopLinks.java",
        ],
        check=True,
    )


def reconcile(stats):
    assert "varSyntax" in stats and not stats.get("varRepeatedSyntax", 0)
    d = {col: stats.get(col, 0) for col in columns}
    assert d["varSyntax"] == sum(d[f"var_{s}_syntax"] for s in scopes)
    for s in scopes:
        assert d[f"var_{s}_syntax"] == sum(d[f"var_{s}_{n}"] for n in states[1:])
    assert sum(d[f"var_{s}_mapped"] for s in scopes) == sum(
        d[f"varMapped_{k}"] for k in kinds
    )
    for k in kinds[:-1]:
        assert d[f"varMapped_{k}"] + d[f"varExtra_{k}"] == stats.get(f"decl_{k}", 0)
    assert sum(d[k] for k in d if k.startswith("varAccess_")) == stats.get(
        "boundAccess", 0
    )
    assert d["varUnbound_read"] + d["varUnbound_write"] == stats.get("unboundAccess", 0)
    return d


def trace(tree, start, distance):
    nodes, edges, points = [], [], []
    while start:
        end, op, point = tree[start]
        assert point.startswith(str(start) + "@")
        nodes.append(point.rsplit("/", 2)[-2])
        points.append(point)
        if end:
            edges.append(op)
        start = end
        assert len(nodes) <= 25
    assert (len(nodes) - 1) == distance and distance != 0
    return dict(
        steps=distance,
        **{k: nodes.count(k) for k in kinds[:-1]},
        **{
            k: edges.count(k)
            for k in (
                "use",
                "store",
                "load",
                "argument",
                "return",
                "receiver",
                "unresolvedReceiver",
            )
        },
        transfers=" ".join(edges),
        points=" | ".join(points),
    )


def witnesses(stream, gold):
    trees = [{}, {}]
    targets = defaultdict(list)
    for raw in stream:
        if raw.startswith((b"P\t0\t", b"P\t1\t")):
            _, mode, node, parent, edge, point = raw.decode().rstrip("\n").split("\t")
            tree = trees[int(mode)]
            assert int(node) not in tree
            tree[int(node)] = (int(parent), edge, point)
        elif raw.startswith(b"R\t"):
            row = raw.decode().rstrip("\n").split("\t")
            if row[2] in gold:
                targets[row[2]].append(row)
    for name in sorted(gold):
        matches = targets[name]
        for j, mode in enumerate(("values", "receiver")):
            distance, start = (-1, 0)
            if len(matches) == 1:
                distance, start = map(int, matches[0][10 + 2 * j : 12 + 2 * j])
            yield dict(
                method=name,
                matches=len(matches),
                mode=mode,
                **trace(trees[j], start, distance),
            )


def loop_controls(worker):
    programs = {
        "skip": {0},
        "carry": {2},
        "empty": {0},
        "previous": {0},
        "overwritten": set(),
        "mandatory": set(),
        "different": set(),
        "blocked": set(),
    }
    source = Path("whole/LoopControl.java")
    subprocess.run(
        [
            "java",
            "-m",
            "jdk.compiler/com.sun.tools.javac.Main",
            "-proc:none",
            "-d",
            classes,
            source,
        ],
        check=True,
    )
    raw = subprocess.check_output(["java", "-cp", classes, "LoopControl"], text=True)
    trials = {}
    for line in raw.splitlines():
        case, n, value, observed = line.split(",")
        key = case, int(n), int(value)
        assert key not in trials
        trials[key] = observed
    assert len(trials) == 48
    files = {source.name: source.read_bytes()}
    lines = source.read_text().splitlines()
    records = []
    for case, expected_changes in programs.items():
        (line,) = [i for i, t in enumerate(lines, 1) if f"void {case}(" in t]
        seeds = dict(
            anchors=[f"{source.name}:{line}-{line} {case}"], stack=[], lines=[]
        )
        data = []
        stats = worker.run(files, seeds, lambda p: True, data.append)
        assert stats["logs"] == 1 and not stats["diagnostics"] and not stats["syntax"]
        reconcile(stats)
        (trace,) = list(
            loop_cases(
                data,
                stats,
                {
                    next(
                        row.decode().split("\t")[2]
                        for row in data
                        if row.startswith(b"R\t")
                        and row.decode().split("\t")[2].endswith(" source")
                    )
                },
            )
        )
        assert trace["matches"] == 1 and trace["before"] == -1, (case, trace)
        assert (trace["after"] > 0) == bool(expected_changes or case == "blocked"), (
            case,
            trace,
        )
        for n in range(3):
            a, b = [trials[case, n, value] for value in (9, 11)]
            assert (a != b) == (n in expected_changes)
            records.append(
                dict(case=case, n=n, input9=a, input11=b, changed=int(a != b), **trace)
            )
    coverage.original.save(output / "loop-controls.csv", records)


def loop_cases(stream, stats, gold):
    diffs = {}
    hits = defaultdict(list)
    checked = 0
    bound = 0
    for raw in stream:
        if raw.startswith(b"L\t"):
            i, a, b = map(int, raw.split(b"\t")[1:])
            assert i not in diffs and 1 <= b <= 24 and (a == -1 or a >= b)
            diffs[i] = a, b
        elif raw.startswith(b"R\t"):
            row = raw.decode().rstrip("\n").split("\t")
            checked += 1
            assert int(row[1]) == checked
            before = int(row[12])
            after = before
            if checked in diffs:
                old, after = diffs[checked]
                assert old == before
                bound += 1
            else:
                assert before == -1
            if row[2] in gold:
                hits[row[2]].append((before, after))
    assert checked == stats["methods"] and bound == len(diffs)
    assert stats["loopLinks"] == stats.get("loopCarry", 0) + stats.get("loopSkip", 0)
    assert sum(a < 0 for a, b in diffs.values()) == stats.get("loopGained", 0)
    assert sum(a > b for a, b in diffs.values()) == stats.get("loopCloser", 0)
    for name in sorted(gold):
        rows = hits[name]
        before, after = rows[0] if len(rows) == 1 else (-1, -1)
        yield dict(method=name, matches=len(rows), before=before, after=after)


def controls():
    build()
    cases = {
        "local": ("", "int v=source(); error(v);"),
        "parameter": ("void pass(int p){error(p);}", "pass(source());"),
        "instance": ("int x; void write(int p){int v=p; x=v;}", "error(x);"),
        "static": ("static int x; void write(int p){int v=p; x=v;}", "error(x);"),
        "shadow": ("int x; void write(int p){int x=p;}", "error(x);"),
    }
    worker = coverage.Worker(heap=768, cpus=1)
    records = []
    try:
        for name, (decl, body) in cases.items():
            text = "\n".join(
                (
                    "class V {",
                    "int source(){return 9;}",
                    "void error(int n){}",
                    decl,
                    "void run(){"
                    + ("write(source());" if "write" in decl else "")
                    + "}",
                    "void observe(){" + body + "}",
                    "}",
                )
            )
            anchor = "observe" if name != "parameter" else "pass"
            line = 6 if name != "parameter" else 4
            seeds = dict(anchors=[f"V.java:{line}-{line} {anchor}"], stack=[], lines=[])
            raw = []
            stats = worker.run(
                {"V.java": text.encode()}, seeds, lambda p: True, raw.append
            )
            assert (
                not stats["diagnostics"] and not stats["syntax"] and stats["logs"] == 1
            )
            d = reconcile(stats)
            assert d["varSyntax"] == sum(d[f"var_{scope}_mapped"] for scope in scopes)
            for path in witnesses(raw, {"V.java:2-2 source"}):
                assert path["matches"] == 1
                if name == "shadow":
                    assert path["steps"] == -1
                else:
                    assert path["steps"] > 0 and path[name]
                    if name in ("static", "instance"):
                        assert all(
                            path[k]
                            for k in ("local", "parameter", "argument", "store", "load")
                        )
                        assert path["static"] + path["instance"] == 1
                records.append(dict(case=name, **d, **path))
        loop_controls(worker)
    finally:
        worker.close()
    coverage.original.save(output / "controls.csv", records)


def replay():
    cases = coverage.read(dest / "eligibility.csv")
    assert len(cases) == expected
    inventories, paths, loops = [], [], []
    seen = {}
    for view in ("prior", "all"):
        audits = {r["issue"]: r for r in coverage.read(dest / (view + "-audit.csv"))}
        assert len(audits) == expected
        for case in cases:
            k = case["issue"]
            folder = dest / ("graphs-" + view)
            stats = json.loads((folder / (k + ".all.json")).read_bytes())
            source = folder / (k + ".all.tsv.gz")
            audit = audits[k]
            assert stats["issue"] == k and stats["digest"] == audit["digest"]
            assert stats["sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
            d = reconcile(stats)
            assert seen.setdefault(k, d) == d
            values = dict(issue=k, view=view, primary=case["primary"])
            inventories.append(values | d)
            _, gold = read_inputs(k, case)
            with gzip.open(source, "rb") as stream:
                changes = list(loop_cases(stream, stats, gold))
            assert sum(r["before"] > 0 for r in changes) == int(
                audit["receiver_targets"]
            )
            loops.extend(values | r for r in changes)
            with gzip.open(source, "rb") as stream:
                rows = list(witnesses(stream, gold))
            for mode in ("values", "receiver"):
                subset = [r for r in rows if r["mode"] == mode]
                assert len(subset) == len(gold)
                assert sum(r["matches"] == 1 for r in subset) == int(
                    audit["declared_targets"]
                )
                assert sum(r["steps"] > 0 for r in subset) == int(
                    audit[mode + "_targets"]
                )
            paths.extend(values | r for r in rows)
    assert len(seen) == expected
    coverage.original.save(output / "cases.csv", inventories)
    coverage.original.save(output / "paths.csv", paths)
    coverage.original.save(output / "loops.csv", loops)


if __name__ == "__main__":
    assert __debug__ and wave in ("thirteenth", "fourteenth", "fifteenth", "sixteenth", "seventeenth", "eighteenth")
    output.mkdir(parents=True, exist_ok=True)
    {"build": controls, "audit": replay}[sys.argv[2]]()
