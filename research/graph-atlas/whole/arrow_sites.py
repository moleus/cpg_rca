"""Trace only the three outstanding sites in panel 19. Never add a graph edge."""
import csv
import json
import lzma
import os
import re
import subprocess
import sys
import tempfile
from hashlib import file_digest, sha256
from pathlib import Path

from whole.cuts43 import CLASSES, PANEL, RESULTS, build, engine, read, save
from whole.parser19 import parser

ROOT = RESULTS.parents[1]
OUT = RESULTS / "arrow_sites"
CASES = ("ARROW-401", "ARROW-402", "ARROW-17785")
FIELDS = ("path start end line column kind owner before after retained attached sameSite "
          "atStart sameSpan differentIdentity entered nearestEntered firstSkipped ancestry branch").split()
HOOK = """
    final ArrowSites probe = new ArrowSites();
"""


def compile_probe():
    build()
    main = CLASSES / "Whole.java"
    src = main.read_text()
    for key, replacement in (
        ("    static final int CAP = 24;", HOOK + "    static final int CAP = 24;"),
        ("task.analyze();", "g.probe.freeze(g,parsed);\n            task.analyze();"),
        ("g.output();", "g.probe.compare(g,parsed);\n            g.output();"),
    ):
        assert src.count(key) == 1
        src = src.replace(key, replacement)
    main.write_text(src)
    # Keep the original generic scan override and its bridge in VariableCoverage.
    visitor = CLASSES / "VariableCoverage.java"
    start = "public Integer scan(Tree t, Void v) {"
    assert visitor.read_text().count(start) == 1
    visitor.write_text(visitor.read_text().replace(start, start + "\n        if (t != null) probe.entered.add(t);"))
    # Compile hierarchy together so all inherited descriptors are resolved in one pass.
    inputs = [CLASSES / (name + ".java") for name in ("VariableGraph", "Whole", "Coverage", "VariableCoverage")]
    inputs.extend(Path("whole", x + ".java") for x in ("Detail", "Extra", "Placebo", "LoopLinks", "FlowCuts"))
    subprocess.run(["java", "-Xmx512m", "-XX:ActiveProcessorCount=2", "-m",
                    "jdk.compiler/com.sun.tools.javac.Main", "-proc:none", "-cp", CLASSES,
                    "-d", CLASSES, *inputs, ROOT / "whole/ArrowSites.java"], check=True)


def template(raw, row, methods):
    # javac offsets count UTF-16 code units. Check the entire call span against
    # a single template directive and locate the preceding textual method header.
    assert "/codegen/templates/" in row["path"]
    encoded = raw.decode("utf-8").encode("utf-16-le")
    start, end = 2 * int(row["start"]), 2 * int(row["end"])
    prefix = encoded[:start].decode("utf-16-le")
    term = encoded[start:end].decode("utf-16-le")
    line = int(row["line"])
    assert prefix.count("\n") + 1 == line
    offset = len(prefix.rsplit("\n", 1)[-1])
    assert offset + 1 == int(row["column"])
    lines = raw.decode("utf-8").splitlines()
    directive = re.search(r"<#if\b[^>]*>", lines[line-1])
    assert directive and directive.start() <= offset < offset + len(term) <= directive.end()
    predicate, = re.findall(r"(\w+)\(", term)
    assert predicate in ("startsWith", "starts_with")
    previous = [(j, m[1]) for j, s in enumerate(lines[:line-1], 1)
                if (m := re.search(r"\bvoid\s+(\w+)\s*\(.*\)\s*\{\s*$", s))]
    header, name = previous[-1]
    assert name in ("write", "get") and line - header in (1, 2)
    assert row["branch"] == "lhs" and row["nearestEntered"] == "ASSIGNMENT"
    assert row["firstSkipped"] in ("GREATER_THAN", "CONDITIONAL_EXPRESSION")
    assert row["owner"] == "0" and row["entered"] == "0"
    assert row["sameSite"] == row["sameSpan"] == row["attached"] == "1"
    assert row["differentIdentity"] == "0" and row["before"] == row["retained"]
    candidates = [m for m, role in methods.values() if m.rsplit(":", 1)[0] == row["path"]]
    spans = [tuple(map(int, key.rsplit(":", 1)[1].split(" ", 1)[0].split("-"))) for key in candidates]
    assert not any(a <= line <= b for a, b in spans)
    return dict(directive="if", predicate=predicate, headerLine=header, templateMethod=name,
                fileMethods=len(spans), coveringMethods=0)


def inspect(issue, ref):
    case = engine.by_key(engine.wave + "-census")[issue]
    assert case["parent"] == ref["parent"] and case["java_manifest_sha256"] == ref["manifest"]
    files = engine.sources(case)
    seeds = engine.observations(issue, "all")
    assert sha256(json.dumps(seeds, sort_keys=True).encode()).hexdigest() == ref["roots_sha256"]
    spec, = (r for r in read(PANEL / "parser.csv") if r["issue"] == issue)
    methods, depth, sites, columns = {}, {}, [], None

    def observe(line):
        nonlocal columns
        if line.startswith(b"ARROWSITE\t"):
            raw = line.decode().rstrip("\n").split("\t")[1:]
            sites.append(dict(zip(FIELDS, raw, strict=True)))
        elif line.startswith(b"R\t"):
            _, idx, method, *data = line.decode().split("\t")
            assert int(idx) == len(methods) + 1
            methods[int(idx)] = method, int(data[6])
        elif line.startswith(b"Z\t"):
            _, i, *data = line.split()
            if i == b"0":
                assert columns is None
                columns = data.index(b"deep_receiver"), data.index(b"deep_bothcall")
            else:
                assert int(i) not in depth
                depth[int(i)] = tuple(int(data[k]) for k in columns)

    with parser(spec["parser"]):
        worker = engine.Worker(heap=5400, cpus=2, extra=True, log_info=True)
        try:
            stats = worker.run(files, seeds, engine.production_for(engine.wave, engine.prod), observe)
        except BaseException:
            if worker.proc is not None and worker.proc.poll() is None:
                worker.proc.kill()
                worker.proc.wait()
            raise
        finally:
            worker.close()
    checked = ("digest parsed methods boundMethods nodes edges boundAccess unboundAccess "
               "sourceInvocations scannedSites siteSource siteOther siteUncertain unvisitedSites "
               "stillAttached detached syntheticSites logs frameCalls syntax diagnostics "
               "extra_deep_receiver_nodes extra_deep_bothcall_nodes").split()
    for key in checked:
        assert str(stats.get(key, 0)) == (ref[key] or "0"), (issue, key)
    cuts, = (r for r in read(RESULTS / "cuts43/nineteenth/graphs.csv") if r["issue"] == issue)
    assert cuts["graph"] == stats["digest"] and columns is not None
    for k, v in stats.items():
        if k.startswith("cut_"):
            assert int(cuts[k] or 0) == v
    row, = sites
    assert int(row["before"]) == stats["sourceInvocations"] == stats["scannedSites"] + 1
    assert int(row["attached"]) == stats["stillAttached"]
    assert stats["unvisitedSites"] == 1 and len(methods) == stats["methods"]
    path = row["path"]
    assert path in files
    owner = int(row["owner"])
    method, role = methods.get(owner, ("", 0))
    assert not owner or method.startswith(path + ":")
    data, call = depth.get(owner, (-1, -1))
    row.update(parent=case["parent"], graph=ref["digest"], parser=spec["parser"],
               parsed=stats["parsed"], methods=stats["methods"], scanned=stats["scannedSites"],
               production=int(engine.production_for(engine.wave, engine.prod)(path)),
               file_sha256=sha256(files[path]).hexdigest(), owner_sha256=sha256(method.encode()).hexdigest(),
               role=role, data=data, call=call, logCalls=stats["logs"], frameCalls=stats["frameCalls"])
    row.update(template(files[path], row, methods))
    return dict(issue=issue, **row), methods, depth


def evaluate(snapshots):
    methods_path = PANEL / "methods.tsv.xz"
    expected, = [line.split()[0] for line in (PANEL / "export.sha256").read_text().splitlines()
                 if line.endswith("/methods.tsv.xz")]
    with methods_path.open("rb") as f:
        assert file_digest(f, "sha256").hexdigest() == expected
    seen = set()
    with lzma.open(methods_path, "rt") as f:
        reader = csv.reader(f, delimiter="\t")
        assert next(reader)[15] == "all_role"
        for r in reader:
            issue = r[0]
            if issue not in snapshots or not r[1].isdecimal():
                continue
            idx = int(r[1])
            assert (issue, idx) not in seen
            seen.add((issue, idx))
            assert snapshots[issue][1][idx] == (r[2], int(r[15]))
    assert len(seen) == sum(len(v[1]) for v in snapshots.values())
    result = []
    for issue, (row, methods, depth) in snapshots.items():
        owner = int(row["owner"])
        targets = {int(r["id"]): r for r in read(PANEL / "evaluation/edits.csv") if r["issue"] == issue}
        assert targets and targets.keys() <= methods.keys()
        roots = {i for i, (_, role) in methods.items() if role}
        row.update(direct=int(owner in targets), rootMethods=len(roots), edits=len(targets))
        for i in sorted(roots | set(targets) | ({owner} if owner else set())):
            key, role = methods[i]
            same = key.rsplit(":", 1)[0] == row["path"]
            assert not same
            data, call = depth.get(i, (-1, -1))
            edit = targets.get(i)
            if edit:
                assert [role, data, call] == [int(edit[k]) for k in ("role", "deep_receiver", "deep_bothcall")]
            result.append(dict(issue=issue, id=i, owner=int(i == owner), sameFile=int(same),
                               role=role, direct=int(bool(edit)), data=data, call=call,
                               registered=edit["registered"] if edit else ""))
    return result


def main():
    assert __debug__ and sys.argv[1:] in (["build"], ["verify"])
    assert engine.wave == "nineteenth"
    assert os.environ["GIT_NO_LAZY_FETCH"] == os.environ["GIT_NO_REPLACE_OBJECTS"] == "1"
    if sys.argv[1] == "build":
        assert not OUT.exists()
        compile_probe()
    else:
        assert (OUT / "sites.csv").exists() and (OUT / "relations.csv").exists()
    graph = {r["issue"]: r for r in read(PANEL / "graphs.csv") if r["view"] == "all"}
    assert {k for k, r in graph.items() if int(r["unvisitedSites"] or 0)} == set(CASES)
    totals = [r for r in read(ROOT / "results/cuts43-calls.csv") if r["panel"] == "all"]
    assert sum(int(r["explicit"]) for r in totals) == 21208607
    assert sum(int(r["unvisitedSites"]) for r in totals) == len(CASES)
    snapshots = {}
    for issue in CASES:
        snapshots[issue] = inspect(issue, graph[issue])
        print(issue, snapshots[issue][0]["ancestry"], flush=True)
    relations = evaluate(snapshots)
    for name, rows in (("sites", [v[0] for v in snapshots.values()]), ("relations", relations)):
        dest = OUT / (name + ".csv")
        save(dest, rows)
        with tempfile.TemporaryDirectory() as work:
            fresh = Path(work) / dest.name
            save(fresh, rows)
            assert dest.read_bytes() == fresh.read_bytes()
            print(sha256(fresh.read_bytes()).hexdigest(), dest.name, flush=True)


if __name__ == "__main__":
    main()
