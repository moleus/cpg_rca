"""Replay complete source trees and account for observed access nodes with no declaration."""

import csv
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

# The historical reader takes its workspace from argv[1] at import time.
# Here argv[1] is the subcommand or report key, so pass W only to the reader.
def load_engine():
    original = sys.argv
    workspace = Path(os.environ["W"]).resolve(strict=True)
    try:
        sys.argv = [original[0], str(workspace)]
        from atlas import ninth_graph as engine
    finally:
        sys.argv = original
    assert engine.cache == workspace / "twentieth"
    return engine


engine = load_engine()


def build(classes):
    assert not classes.exists()
    classes.mkdir(parents=True)
    inputs = []
    for name in ("VariableGraph", "Whole", "Coverage", "VariableCoverage"):
        path = Path("runtime" if name == "VariableGraph" else "whole", name + ".java")
        source = path.read_text()
        assert source.count("final class " + name + " extends ") == 1
        source = source.replace("final class " + name + " extends ", "class " + name + " extends ")
        if name == "Whole":
            assert source.count("new Whole(") == 1
            source = source.replace("new Whole(", "new AccessOrigins(")
        (classes / path.name).write_text(source)
        inputs.append(classes / path.name)
    inputs.extend(Path("whole", name + ".java") for name in ("Detail", "Extra", "Placebo", "LoopLinks", "AccessOrigins"))
    subprocess.run(["java", "-m", "jdk.compiler/com.sun.tools.javac.Main", "-proc:none", "-d", classes, *inputs], check=True)
    worker = engine.Worker(heap=512, cpus=2, extra=True, log_info=True)
    try:
        files = {"A.java": b"""class A {
          int x;
          void put(java.awt.Point p, int val) {int y = val; x = y; p.x = x; p.y = 1;}
          int get(java.awt.Point p) {int x = 1; return p.x + this.x + x;}
        }"""}
        stats = worker.run(files, {}, lambda _: True, lambda _: None)
        validate(stats)
        assert stats["touch_instance_jdk_cross_symbols"] == stats["touch_instance_jdk_write_symbols"] == 1
        assert stats["varAccess_instance_write"] == stats["varAccess_local_read"] - 1 == 1
        assert stats["varUnbound_write"] == 2 and stats["varUnbound_read"] == 1
    finally:
        worker.close()


def validate(stats):
    extra = sum(v for k, v in stats.items() if k.startswith("extraParameter_"))
    assert extra == stats.get("varExtra_parameter", 0)
    assert extra == sum(v for k, v in stats.items() if k.startswith("parameterSite_"))
    for op in ("read", "write"):
        observed = stats.get("varUnbound_" + op, 0)
        by_kind = sum(v for k, v in stats.items() if k.startswith("origin_" + op + "_"))
        by_identity = sum(v for k, v in stats.items() if k.startswith("touch_") and k.endswith("_" + op + "s"))
        init = sum(v for k, v in stats.items() if k.startswith("origin_" + op + "_initializer_"))
        assert observed == by_kind == by_identity + init
        assert by_identity == sum(v for k, v in stats.items() if k.startswith("construct_" + op + "_"))
        assert init == (stats.get("unattributedInitializer", 0) if op == "write" else 0)


def replay(classes, key, graph, out):
    assert graph["view"] == "all" and graph["issue"] == key
    case = engine.by_key("twentieth-census")[key]
    assert case["parent"] == graph["parent"] and case["java_manifest_sha256"] == graph["manifest"]
    seeds = engine.observations(key, "all")
    assert hashlib.sha256(json.dumps(seeds, sort_keys=True).encode()).hexdigest() == graph["roots_sha256"]
    assert (classes / "AccessOrigins.class").is_file()
    large = case["repo"] == "netbeans"
    if large:
        os.environ["JAVA_TOOL_OPTIONS"] = os.environ.get("JAVA_TOOL_OPTIONS", "") + " -XX:NewSize=512m -XX:MaxNewSize=512m"
    worker = engine.Worker(heap=int(os.environ.get("BIG_HEAP", "9200")) if large else 2600, cpus=3, extra=True, log_info=True)
    writers = {1: set(), 3: set()}

    def observe(line):
        if line.startswith(b"U\t"):
            _, mode, method = line.split()
            indices = writers[int(mode)]
            assert 0 < int(method) <= int(graph["methods"]) and int(method) not in indices
            indices.add(int(method))

    try:
        files = engine.sources(case)
        stats = worker.run(files, seeds, engine.production_for(engine.wave, engine.prod), observe)
    finally:
        worker.close()
    validate(stats)
    for k in ("digest", "parsed", "methods", "boundMethods", "edges", "nodes", "boundAccess", "unboundAccess",
              "sourceInvocations", "varSyntax", "varUnbound_read", "varUnbound_write", "unattributedInitializer",
              "siteUncertain", "diagnostics", "syntax", "logs", "frameCalls", "exactFrameNodes"):
        assert str(stats.get(k, 0)) == (graph[k] or "0"), (key, k, graph[k], stats.get(k))
    # Post-replay count only. Direct labels never enter javac or its searches.
    with Path("whole/results/twentieth/evaluation/edits.csv").open() as f:
        edits = {int(r["id"]): r for r in csv.DictReader(f) if r["issue"] == key}
    for mode, name in ((1, "receiver"), (3, "log")):
        group = "bridge_" + name + "_"
        assert len(writers[mode]) == stats.get(group + "additional", 0)
        hits = writers[mode] & edits.keys()
        if mode == 1:
            assert all(not 0 < int(edits[i]["deep_receiver"]) <= 24 for i in hits)
        stats[group+"addedEdits"] = len(hits)
        stats[group+"addedNonRootEdits"] = sum(edits[i]["role"] == "0" for i in hits)
    out.mkdir(exist_ok=True, parents=True)
    path = out / (key + ".csv")
    temp = path.with_suffix(".writing")
    with temp.open("w") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["issue", "digest", "counter", "n"])
        for k, v in sorted(stats.items()):
            if k.startswith(("origin_", "touch_", "varUnbound_", "extraParameter_", "varExtra_",
                             "bridge_", "parameterSite_", "construct_")) or k == "parsed":
                writer.writerow([key, stats["digest"], k, v])
    if path.exists():
        assert path.read_bytes() == temp.read_bytes()
    temp.replace(path)


if __name__ == "__main__":
    assert __debug__ and engine.wave == "twentieth" and not os.getenv("WHOLE_PLACEBO")
    classes = Path(os.environ["WHOLE_CLASSES"])
    if sys.argv[1:] == ["build"]:
        build(classes)
    else:
        _, issue, reference, output = sys.argv
        with open(reference) as f:
            graphs = [row for row in csv.DictReader(f) if row["view"] == "all" and row["issue"] == issue]
        assert len(graphs) == 1
        replay(classes, issue, graphs[0], Path(output))
