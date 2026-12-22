"""Reconcile previously unvisited calls and remeasure uncapped reachability."""

import gzip
import hashlib
import io
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

from atlas.ninth_graph import LEGACY, observations, prod, production_for, sources, wave
from whole.fit_audit import ROOT, indexed, save, table
from whole.worker import Worker

COLUMNS = [
    "file",
    "start",
    "end",
    "line",
    "column",
    "kind",
    "owner",
    "attached",
    "same",
    "ancestry",
    "assignment",
    "branch",
    "binding",
    "target",
]
STABLE = ["parsed", "methods", "boundMethods", "syntax", "sourceInvocations"]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build(home, visitor):
    home.mkdir(parents=True, exist_ok=False)
    inputs = []
    for name in ("VariableGraph", "Whole", "Coverage", "VariableCoverage"):
        path = Path("runtime" if name == "VariableGraph" else "whole", name + ".java")
        code = path.read_text()
        changes = [("final class " + name + " extends ", "class " + name + " extends ")]
        if name == "Whole":
            changes += [
                ("new Whole(", "new " + visitor + "("),
                (
                    "static final int CAP = 24;",
                    "final Inventory77 audit77 = new Inventory77();\n    static final int CAP = 24;",
                ),
                ("task.analyze();", "g.audit77.probe.freeze(g,parsed);\n            task.analyze();"),
                ("g.output();", "g.audit77.emit(g,parsed);\n            g.output();"),
                (
                    'count("scannedSites");',
                    'count("scannedSites");\n            if (this instanceof Coverage c && c.branch != null) audit77.record(t,c.branch,target,e instanceof ExecutableElement);',
                ),
            ]
        for old, new in changes:
            assert code.count(old) == 1
            code = code.replace(old, new)
        dest = home / path.name
        dest.write_text(code)
        inputs.append(dest)
    inputs.extend(
        Path("whole", x + ".java")
        for x in ("Extra", "LoopLinks", "Detail", "Placebo", "ArrowSites", "Inventory77")
    )
    subprocess.run(
        [
            "java",
            "-Xmx512m",
            "-XX:ActiveProcessorCount=2",
            "-m",
            "jdk.compiler/com.sun.tools.javac.Main",
            "-proc:none",
            "-cp",
            home,
            "-d",
            home,
            *inputs,
        ],
        check=True,
    )


def decode(raw, n):
    ids, depth, keys = {}, {}, None
    for line in io.BytesIO(raw):
        if line.startswith(b"R\t"):
            row = line.rstrip(b"\n").split(b"\t")
            i = int(row[1])
            assert len(row) == 26 and i == len(ids) + 1
            ids[i] = row[2], int(row[9])
        if line.startswith(b"Z\t"):
            row = line.rstrip(b"\n").split(b"\t")
            i = int(row[1])
            if not i:
                assert keys is None and len(set(row[2:])) == len(row[2:])
                keys = [row.index(k) for k in (b"deep_bothcall", b"deep_receiver")]
            else:
                assert i in ids and i not in depth
                depth[i] = tuple(int(row[j]) for j in keys)
                assert all(x == -1 or x > 0 for x in depth[i])
    assert len(ids) == n and keys
    return ids, {i: depth.get(i, (-1, -1)) for i in ids}


def run(home, files, seeds, parser):
    os.environ["WHOLE_CLASSES"] = str(home)
    if parser != "stock":
        patch = Path(os.environ["PARSER77"])
        (item,) = patch.rglob("*.class")
        assert item.name == "VirtualParser$VirtualScanner.class" and sha(item.read_bytes()) == parser
        os.environ["JAVA_TOOL_OPTIONS"] = "--patch-module=jdk.compiler=" + str(patch.resolve())
    buf, ledger = io.BytesIO(), []

    def consume(line):
        if line.startswith(b"M77\t"):
            ledger.append(dict(zip(COLUMNS, line.decode().rstrip("\n").split("\t")[1:], strict=True)))
        else:
            buf.write(line)

    worker = Worker(heap=3072, cpus=1, extra=True, log_info=wave not in LEGACY)
    try:
        stats = worker.run(files, seeds, production_for(wave, prod), consume)
    finally:
        worker.close()
        os.environ.pop("JAVA_TOOL_OPTIONS", None)
    raw = buf.getvalue()
    assert stats["parsed"] == len(files) and stats["edges"] == sum(
        v for k, v in stats.items() if k.startswith("edge_")
    )
    assert stats["sourceInvocations"] == stats["scannedSites"] + stats["unvisitedSites"]
    assert stats["scannedSites"] == sum(stats.get("site" + k, 0) for k in ("Source", "Other", "Uncertain"))
    assert len([r for r in ledger if r["branch"] == "missing"]) == stats["unvisitedSites"]
    comp = io.BytesIO()
    with gzip.GzipFile(filename="", fileobj=comp, mode="wb", mtime=0, compresslevel=2) as gz:
        gz.write(raw)
    stats.update(sha256=sha(comp.getvalue()), stream=sha(raw))
    return stats, ledger, *decode(raw, stats["methods"])


def scope(blob, row):
    start, end = int(row["start"]), int(row["end"])
    body = blob.decode("utf8", errors="replace").encode("utf-16-le")
    if not 0 <= start < end <= len(body) // 2:
        return "invalid", ""
    span = body[2 * start : 2 * end]
    text = body.decode("utf-16-le")
    left = len(body[: 2 * start].decode("utf-16-le"))
    right = left + len(span.decode("utf-16-le"))
    directive = any(m.start() <= left < right <= m.end() for m in re.finditer(r"<[#@][^>\r\n]*>", text))
    return ("directive" if directive else "outside"), sha(span)


def coordinate(r):
    return tuple(r[k] for k in COLUMNS[:7])


def compare(k, old, new, files, legacy):
    a, left, ids, before = old
    b, right, same, after = new
    assert ids == same and all(a[j] == b[j] for j in STABLE)
    missing = [r for r in left if r["branch"] == "missing"]
    candidates = right if legacy else missing
    assert Counter(map(coordinate, candidates)) == Counter(map(coordinate, missing))
    remaining = [r for r in candidates if r["branch"] == "missing"]
    assert len(remaining) == b["unvisitedSites"] == b.get("stillAttached", 0) + b.get("detached", 0)
    assert sum(int(r["attached"]) for r in remaining) == b.get("stillAttached", 0)
    changes = [r for r in candidates if r["branch"] != "missing"]
    if legacy:
        assert len(changes) == b.get("recoveredNew", 0) + b.get("recoveredInvocation", 0)
        for tag in ("Source", "Other", "Uncertain"):
            assert (
                b.get("site" + tag, 0) - a.get("site" + tag, 0)
                == b.get("recovered" + tag, 0)
                == sum(r["binding"] == tag for r in changes)
            )
        for tag in ("fromInitializer", "fromOuter", "fromLhs"):
            assert b.get(tag, 0) == sum(r["branch"] == tag for r in changes)
    fields = (
        "digest",
        "stream",
        "sha256",
        "nodes",
        "edges",
        "scannedSites",
        "siteSource",
        "siteOther",
        "siteUncertain",
        "unvisitedSites",
    )
    info = dict(wave=wave, issue=k, repaired=int(legacy), **{j: a[j] for j in STABLE})
    for j in fields:
        info[j] = a.get(j, 0)
        info[j + "After"] = b.get(j, 0)
    for j, channel in enumerate(("call", "data")):
        for name, state in (("before", before), ("after", after)):
            info[channel + name.title()] = sum(d[j] > 0 for d in state.values())
        info[channel + "Gained"] = sum(before[i][j] < 0 < after[i][j] for i in ids)
        info[channel + "Lost"] = sum(after[i][j] < 0 < before[i][j] for i in ids)
        info[channel + "Changed"] = sum(before[i][j] != after[i][j] for i in ids)
    sites = []
    for r in sorted(candidates, key=lambda x: tuple(x.values())):
        blob = files[r["file"]]
        context, digest = scope(blob, r)
        target, owner = int(r["target"]), int(r["owner"])
        assert (not target or target in ids) and (not owner or owner in ids)
        assert bool(target) == (r["binding"] == "Source")
        sites.append(
            dict(
                wave=wave,
                issue=k,
                **r,
                blob=sha(blob),
                span=digest,
                template=int("/codegen/templates/" in r["file"]),
                context=context,
            )
        )
    print(k, len(ids), "methods", len(missing), "gaps", len(changes), "restored", flush=True)
    return info, sites, before, after


def main(out):
    assert __debug__ and not os.getenv("JAVA_TOOL_OPTIONS") and not os.getenv("WHOLE_PLACEBO")
    out.mkdir(parents=True, exist_ok=True)
    todo = indexed(
        [r for r in table(Path("results/visits77.csv")) if r["wave"] == wave and int(r["unvisitedSites"])]
    )
    assert todo
    census = indexed(table(Path("results", wave + "-census.csv")))
    graphs = indexed([r for r in table(ROOT / wave / "graphs.csv") if r["view"] == "all"])
    legacy = wave in LEGACY
    stock = {} if legacy else indexed([r for r in table(ROOT / wave / "stock.csv") if r["view"] == "all"])
    homes = {}
    for mode in ("Whole", "Coverage") if legacy else ("VariableCoverage",):
        home = Path(os.environ["RUN"]) / wave / mode
        build(home, mode)
        homes[mode] = home
    cases, sites, scores = [], [], {}
    for k, receipt in sorted(todo.items()):
        g, parent = graphs[k], census[k]
        parser = "stock" if legacy else stock[k]["parser"]
        assert receipt["graph"] == g["digest"] and (receipt["visitor"] == "legacy") == legacy
        assert (
            parent["parent"] == g["parent"]
            and g["tree"] == parent["tree"]
            and g["manifest"] == parent["java_manifest_sha256"]
        )
        files, seeds = sources(parent), observations(k, "all")
        assert len(files) == int(parent["regular_java"]) == int(g["parsed"])
        assert sha(json.dumps(seeds, sort_keys=True).encode()) == g["roots_sha256"]
        assert all(int(g[j]) == len(v) for j, v in seeds.items())
        old = run(homes["Whole" if legacy else "VariableCoverage"], files, seeds, parser)
        mismatch = {j: (g.get(j), v) for j, v in old[0].items() if j != "stream" and g.get(j) != str(v)}
        assert not mismatch, (k, mismatch)
        assert old[0]["stream"] == receipt["stream"]
        new = run(homes["Coverage"], files, seeds, parser) if legacy else old
        info, ledger, before, after = compare(k, old, new, files, legacy)
        cases.append(dict(**info, parser=parser, manifest=g["manifest"], roots=g["roots_sha256"]))
        sites.extend(ledger)
        scores[k] = (before, after)
    save(out / (wave + "-cases.csv"), cases)
    save(out / (wave + "-sites.csv"), sites)
    edits = []
    for r in table(ROOT / "turns67" / (wave + "-edits.csv")):
        k, i = r["issue"], int(r["id"])
        if k not in scores:
            continue
        a, b = [v[i] for v in scores[k]]
        assert a[1] == int(r["data"]) == -1 and (a[0] if a[0] <= 24 else -1) == int(r["call"])
        edits.append(
            {"wave": wave, "issue": k, "id": i, "call": a[0], "data": a[1], "callAfter": b[0], "dataAfter": b[1]}
        )
    assert Counter(r["issue"] for r in edits) == {k: int(v["edits"]) for k, v in todo.items()}
    save(out / (wave + "-edits.csv"), edits)


if __name__ == "__main__":
    main(Path(sys.argv[2]))
