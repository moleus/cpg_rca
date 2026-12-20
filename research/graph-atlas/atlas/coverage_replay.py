"""Replay invocation coverage with a separate compiler and checkpoint directory."""

import csv
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

from whole.worker import Worker

from . import original_graph as original
from .data import root
from .report import by_key

base = Path("whole/results/original")
counts = [
    "unattributedVariable",
    "unattributedInitializer",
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
]


def read(path):
    with open(path) as f:
        return list(csv.DictReader(f))


def build(classes):
    classes.mkdir(exist_ok=True, parents=True)
    for name in ("VariableGraph", "Whole"):
        folder = "runtime" if name == "VariableGraph" else "whole"
        src = Path(folder, name + ".java").read_text()
        old = f"public final class {name} extends "
        assert src.count(old) == 1
        src = src.replace(old, f"public class {name} extends ")
        if name == "Whole":
            assert src.count("new Whole(") == 1
            src = src.replace("new Whole(", "new Coverage(")
        (classes / (name + ".java")).write_text(src)
    subprocess.run(
        [
            "java",
            "-m",
            "jdk.compiler/com.sun.tools.javac.Main",
            "-proc:none",
            "-d",
            classes,
            classes / "VariableGraph.java",
            classes / "Whole.java",
            "whole/Detail.java",
            "whole/Extra.java",
            "whole/Placebo.java",
            "whole/Coverage.java",
        ],
        check=True,
    )


def compare(before, after):
    for k in ("parsed", "methods", "sourceInvocations", "syntax"):
        assert int(before[k]) == after[k], (k, before[k], after[k])
    rescued = sum(after.get(k, 0) for k in ("fromInitializer", "fromOuter", "fromLhs"))
    assert after["unvisitedSites"] == after.get("stillAttached", 0) + after.get(
        "detached", 0
    )
    assert rescued == int(before["unvisitedSites"]) - after["unvisitedSites"]
    assert rescued >= after.get("rescuedInMethod", 0)
    assert rescued == after.get("recoveredNew", 0) + after.get("recoveredInvocation", 0)
    for kind in ("Source", "Other", "Uncertain"):
        delta = after.get("site" + kind, 0) - int(before.get("site" + kind, 0))
        assert delta == after.get("recovered" + kind, 0), (kind, delta)
    assert after["sourceInvocations"] == sum(
        after.get(k, 0)
        for k in ("siteSource", "siteOther", "siteUncertain", "unvisitedSites")
    )
    return rescued


def fixtures(old, new):
    examples = {
        "local": "int foo(){ int x=one(); return x; }",
        "field": "int x=one(); int foo(){ return x; }",
        "nested": "int foo(){ return outer().new Inner().x; }",
        "double": "int foo(){ return outer().outer().new Inner().x; }",
        "assignment": "int foo(){ (outer().x)=one(); return x; }",
        "array": "int foo(){ (a[one()])=one(); return x; }",
        "unresolved": "int foo(){ return unknown().new Inner().x; }",
        "shadow": "int foo(){ int x=one(); return this.x; }",
    }
    prefix = "class Q { int[] a; class Inner { int x; } Q outer(){return this;} int one(){return 1;} "
    examples = {
        k: {
            "Q.java": (
                prefix + ("" if k == "field" else "int x; ") + body + "}"
            ).encode()
        }
        for k, body in examples.items()
    }
    examples["duplicate"] = {
        f"{d}/A.java": b"class A { int v=f(); int f(){ int x=f(); return x;} }"
        for d in ("a", "b")
    }
    seeds = {"anchors": [], "stack": [], "lines": []}
    result = []
    for case, files in examples.items():

        def probe(worker, files=files):
            return worker.run(files, seeds, lambda p: True, lambda line: None)

        left, right = probe(old), probe(new)
        rescued = compare(left, right)
        if case in {"field", "local", "shadow"}:
            assert left["digest"] == right["digest"] and not rescued
        elif case == "duplicate":
            assert rescued and right.get("fromInitializer") == rescued
        else:
            assert rescued == (2 if case == "double" else 1), (case, rescued)
        assert not right["unvisitedSites"], case
        result.append(
            dict(
                case=case,
                before=left["unvisitedSites"],
                after=right["unvisitedSites"],
                recovered=rescued,
                **{k: right.get(k, 0) for k in counts},
            )
        )
    return result


def replay():
    assert __debug__ and not os.getenv("WHOLE_PLACEBO")
    os.environ.update(GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1")
    original.ninth_graph.cache = root
    cases, inputs, labels = original.observations()
    census = read(base / "census.csv")
    assert [r["issue"] for r in census] == list(cases)
    prior = by_key("producer-study")
    reference = {
        r["issue"]: r
        for repo in ("flink", "zookeeper")
        for r in read(base / (repo + "-cases.csv"))
    }
    assert reference.keys() == cases.keys()
    dest = root / "coverage-checkpoints"
    classes = dest / "classes"
    build(classes)
    baseline = Path(os.environ["RUN"]) / "classes"
    assert (baseline / "Whole.class").exists()
    os.environ["WHOLE_CLASSES"] = str(baseline)
    old = Worker(heap=512, cpus=1, extra=True)
    old.open()
    os.environ["WHOLE_CLASSES"] = str(classes)
    new = Worker(heap=int(os.getenv("ORIGINAL_HEAP", "5500")), cpus=1, extra=True)
    try:
        try:
            checks = fixtures(old, new)
        finally:
            old.close()
        original.save(dest / "controls.csv", checks)
        print("controls", len(checks), flush=True)
        run_cases(cases, inputs, labels, census, prior, reference, dest, classes, new)
    finally:
        new.close()


def run_cases(cases, inputs, labels, census, prior, reference, dest, classes, new):
    key = hashlib.sha256()
    for path in [
        Path(__file__),
        Path(original.__file__),
        Path(original.ninth_graph.__file__),
        Path("whole/worker.py"),
        Path("whole/source.py"),
        *sorted(classes.glob("*.class")),
    ]:
        key.update(hashlib.sha256(path.read_bytes()).digest())
    subset = set(sys.argv[2:])
    assert subset <= cases.keys()
    results = {}
    for r in sorted(
        census, key=lambda a: (-int(cases[a["issue"]]["strict"]), a["issue"])
    ):
        k = r["issue"]
        case = cases[k]
        assert r["repo"] == case["repo"] and r["parent"] == case["parent"]
        assert r["dataset"] == "original" and not int(r["nonregular_java"])
        top = json.loads(prior[k]["producers_top"])
        stamp = key.copy()
        stamp.update(
            json.dumps(
                [r, case, inputs[k], labels[k], top, reference[k]], sort_keys=True
            ).encode()
        )
        path = dest / (k + ".json")
        data = json.loads(path.read_bytes()) if path.exists() else {}
        if data.get("key") != stamp.hexdigest():
            if subset and k not in subset:
                continue
            files = original.ninth_graph.sources(r)
            collect = original.Collect(labels[k])
            stats = new.run(files, inputs[k], original.ninth_graph.prod, collect)
            rescued = compare(reference[k], stats)
            data = collect.finish(case, inputs[k], files, stats, top)
            del files, collect
            summary = data["summary"]
            summary.update(
                before_unvisited=int(reference[k]["unvisitedSites"]), recovered=rescued
            )
            summary.update({col: stats.get(col, 0) for col in counts})
            assert summary["unique"] == int(case["gold"])
            data["key"] = stamp.hexdigest()
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data))
            tmp.replace(path)
            print(k, rescued, stats["unvisitedSites"], flush=True)
        assert data["summary"]["issue"] == k
        assert [t["method"] for t in data["targets"]] == labels[k]
        results[k] = data
    assert results and (subset or results.keys() == cases.keys())
    ordered = [results[k] for k in cases if k in results]
    original.save(dest / "cases.csv", [d["summary"] for d in ordered])
    original.save(dest / "targets.csv", [t for d in ordered for t in d["targets"]])
    print("verified", len(ordered), "of", len(cases))


if __name__ == "__main__":
    replay()
