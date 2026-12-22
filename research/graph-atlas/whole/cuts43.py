"""Verify declaration identity on value edges and ablate them without changing the graph."""

import csv
import hashlib
import json
import os
import subprocess
import sys
from contextlib import nullcontext
from pathlib import Path


def load_engine():
    original = sys.argv
    workspace = Path(os.environ["W"]).resolve(strict=True)
    try:
        sys.argv = [original[0], str(workspace)]
        from atlas import ninth_graph
    finally:
        sys.argv = original
    assert ninth_graph.cache == workspace / ninth_graph.wave
    return ninth_graph


engine = load_engine()
RESULTS = Path(os.environ["R"]) / "whole/results"
PANEL = RESULTS / engine.wave
DEST = Path(os.environ["CUT_WORK"]) / engine.wave
CLASSES = Path(os.environ["WHOLE_CLASSES"])
COLUMNS = ("full", "local", "parameter", "instance", "static", "localsAndParams", "fields", "variables")


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def save(path, values):
    assert values
    if path.exists():
        assert read(path) == [{k: str(v) for k, v in row.items()} for row in values]
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    with temp.open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(values[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(values)
    temp.replace(path)


def build():
    CLASSES.mkdir(parents=True, exist_ok=False)
    inputs = []
    for name in ("VariableGraph", "Whole", "Coverage", "VariableCoverage"):
        path = Path("runtime" if name == "VariableGraph" else "whole", name + ".java")
        source = path.read_text()
        assert source.count("final class " + name + " extends ") == 1
        source = source.replace("final class " + name + " extends ", "class " + name + " extends ")
        if name == "Whole":
            assert source.count("new Whole(") == 1
            source = source.replace("new Whole(", "new FlowCuts(")
        (CLASSES / path.name).write_text(source)
        inputs.append(CLASSES / path.name)
    inputs.extend(Path("whole", name + ".java") for name in ("Detail", "Extra", "Placebo", "LoopLinks", "FlowCuts"))
    subprocess.run(["java", "-Xmx512m", "-XX:ActiveProcessorCount=2", "-m",
                    "jdk.compiler/com.sun.tools.javac.Main", "-proc:none", "-d", CLASSES, *inputs], check=True)


def run(files, seeds, prod, heap, groups):
    found, depths, names, missing = {}, {}, {}, {}
    scopes = []
    column = None

    def observe(line):
        nonlocal column
        if line.startswith(b"GROUP43\t"):
            _, name, *paths = line.decode().rstrip("\n").split("\t")
            assert name not in groups and len(set(paths)) == len(paths) > 1 and set(paths) <= files.keys()
            groups[name] = paths
        elif line.startswith(b"MISSED43\t"):
            _, idx, group, expr, role = line.decode().split()
            i = int(idx)
            assert i not in missing and int(expr) >= 0 and int(role) in range(4)
            missing[i] = {"group": group, "expressions": int(expr), "role": int(role)}
        elif line.startswith(b"SCOPE43\t"):
            _, file, pos, number, parent, syntax, symbol, kind = line.decode().rstrip("\n").split("\t")
            assert file in files
            scopes.append({"path": file, "position": int(pos), "line": int(number), "parent": parent,
                           "syntax": syntax, "symbol": symbol, "kind": kind})
        elif line.startswith(b"CUT43\t"):
            _, idx, *v = line.split()
            i = int(idx)
            assert i not in found and len(v) == len(COLUMNS)
            values = tuple(map(int, v))
            assert values[0] > 0
            assert all(d == -1 or d >= values[0] for d in values)
            assert values[-1] == -1 or all(0 < d <= values[-1] for d in values)
            for index, start in ((5, 1), (6, 3)):
                length = values[index]
                assert length == -1 or all(0 < d <= length for d in values[start:start + 2])
            found[i] = values
        elif line.startswith(b"Z\t"):
            _, idx, *v = line.split()
            i = int(idx)
            if not i:
                assert column is None
                column = v.index(b"deep_receiver")
            elif int(v[column]) > 0:
                assert i not in depths
                depths[i] = int(v[column])
        elif line.startswith(b"R\t") and heap == 512:
            _, idx, method, _ = line.split(b"\t", 3)
            names[method.split()[-1].decode()] = int(idx)

    worker = engine.Worker(heap=heap, cpus=2, extra=True, log_info=True)
    try:
        stats = worker.run(files, seeds, prod, observe)
    except BaseException:
        if worker.proc is not None and worker.proc.poll() is None:
            worker.proc.kill()
            worker.proc.wait()
        raise
    finally:
        worker.close()
    assert len(groups) == stats.get("cut_duplicate_types", 0)
    assert len(set().union(*groups.values())) == stats["cut_duplicate_files"]
    stats["cut_identical_types"] = sum(len({files[p] for p in paths}) == 1 for paths in groups.values())
    assert column is not None and depths == {k: v[0] for k, v in found.items()}
    for kind in COLUMNS[1:5]:
        for op in ("read", "write"):
            assert stats.get(f"cut_{kind}_{op}s", 0) == stats.get(f"varAccess_{kind}_{op}", 0)
    for j, kind in enumerate(COLUMNS[1:], 1):
        assert stats.get(f"cut_{kind}_lost", 0) == sum(v[j] == -1 for v in found.values())
        assert stats.get(f"cut_{kind}_longer", 0) == sum(v[j] > v[0] for v in found.values())
    for scope in ("local", "field", "parameter"):
        assert sum(v for k, v in stats.items() if k.startswith(f"cut_syntax_{scope}_")) == stats.get(f"var_{scope}_mapped", 0)
    counts = {k: v for k, v in stats.items() if k.startswith("cut_bind_")}
    assert sum(counts.values()) == stats["methods"] == stats["boundMethods"] + len(missing)
    assert sum(v for k, v in counts.items() if k.endswith("_bound")) == stats["boundMethods"]
    assert all(1 <= i <= stats["methods"] for i in missing)
    return stats, found, names, scopes, missing


def controls():
    for decl, cut in (("int x;", 3), ("static int x;", 4)):
        source = ("class A { " + decl + " void warn(int k) {} void put(int p) { x=p; } "
                  "void print() {int a=x; warn(a);} void unrelated(){int x=4; x++;} }")
        stats, found, names, scopes, missing = run({"A.java": source.encode()}, {"anchors": ["A.java:1-1 print"]},
                                                   lambda _: True, 512, {})
        assert not missing
        assert not scopes
        assert names["unrelated"] not in found and stats["logs"] == 1
        path = found[names["put"]]
        assert path[1] == path[cut] == path[5] == path[6] == path[7] == -1 and path[7-cut] == path[2] == path[0]
    source = b"class A { void warn(int k){} void call(){f(3);} void f(int n){warn(n);} }"
    _, found, names, scopes, missing = run({"A.java": source}, {"anchors": ["A.java:1-1 f"]}, lambda _: True, 512, {})
    assert not missing
    assert not scopes
    v = found[names["call"]]
    assert v[2] == v[5] == v[7] == -1 and v[0] == v[1] == v[3] == v[4] == v[6]
    for package in ("p", "q"):
        files = {"first/A.java": b"package p; class A { void a(){a();} }",
                 "second/A.java": f"package {package}; class A {{ void b(){{b();}} }}".encode()}
        stats, _, _, _, missing = run(files, {}, lambda _: True, 512, {})
        duplicate = int(package == "p")
        assert stats["methods"] == 2 and stats["cut_duplicate_files"] == 2 * duplicate
        assert stats.get("cut_duplicate_types", 0) == duplicate
        assert stats.get("cut_bind_production_conflict_missing", 0) == len(missing) == duplicate
        group = "conflict" if duplicate else "ordinary"
        assert sum(stats.get(f"cut_{s}_production_{group}", 0)
                   for s in ("siteSource", "siteOther", "siteUncertain", "unvisitedSites")) == 2


def process(g):
    k = g["issue"]
    case = engine.by_key(engine.wave + "-census")[k]
    assert g["parent"] == case["parent"] and g["manifest"] == case["java_manifest_sha256"]
    seeds = engine.observations(k, "all")
    assert hashlib.sha256(json.dumps(seeds, sort_keys=True).encode()).hexdigest() == g["roots_sha256"]
    large = case["repo"] == "netbeans"
    if large:
        os.environ["JAVA_TOOL_OPTIONS"] = os.environ.get("JAVA_TOOL_OPTIONS", "") + " -XX:NewSize=512m -XX:MaxNewSize=512m"
    context = nullcontext()
    if engine.wave == "nineteenth":
        from whole.parser19 import parser
        spec, = (r for r in read(PANEL / "parser.csv") if r["issue"] == k)
        context = parser(spec["parser"])
    groups = {}
    with context:
        stats, found, _, scopes, missing = run(engine.sources(case), seeds, engine.production_for(engine.wave, engine.prod),
                                               int(os.environ.get("BIG_HEAP", "9200")) if large else 5400, groups)
    for field in ("digest", "parsed", "methods", "boundMethods", "edges", "nodes", "boundAccess", "unboundAccess",
                  "edge_use", "edge_load", "edge_store", "sourceInvocations", "varSyntax", "diagnostics", "syntax",
                  "logs", "frameCalls", "exactFrameNodes", "extra_deep_receiver_nodes"):
        assert str(stats.get(field, 0)) == (g[field] or "0"), (k, field)
    n = int(g["methods"])
    assert all(1 <= i <= n for i in found)
    empty = (-1,) * len(COLUMNS)
    signature = hashlib.sha256()
    for i in range(1, n+1):
        signature.update((",".join(map(str, (i, *found.get(i, empty)))) + "\n").encode())
    data = {"issue": k, "graph": g["digest"], "methods": n, "reached": len(found), "signature": signature.hexdigest()}
    data.update({a: stats[a] for a in sorted(stats) if a.startswith("cut_")})
    save(DEST / "graphs" / (k + ".csv"), [data])
    if groups:
        save(DEST / "conflicts" / (k + ".csv"),
             [{"issue": k, "name": name, "path": p} for name, paths in sorted(groups.items()) for p in paths])
    if missing:
        save(DEST / "unbound" / (k + ".csv"), [dict(issue=k, id=i, **r) for i, r in sorted(missing.items())])
    if scopes:
        save(DEST / "scope" / (k + ".csv"), [dict(issue=k, **r) for r in sorted(scopes, key=lambda x: tuple(x.values()))])
    rows = []
    for e in read(PANEL / "evaluation/edits.csv"):
        if e["issue"] != k:
            continue
        i = int(e["id"]) if e["id"].isdigit() else None
        v = found.get(i, empty)
        assert (i is None or 1 <= i <= n) and v[0] == int(e["deep_receiver"])
        rows.append(dict(issue=k, id=e["id"], role=e["role"], registered=e["registered"],
                         bound=int(i not in missing) if i else -1,
                         **dict(zip(COLUMNS, v, strict=True))))
    if rows:
        save(DEST / "edits" / (k + ".csv"), rows)
    print(k, n, len(found), len(rows), flush=True)


if __name__ == "__main__":
    assert __debug__ and engine.wave in ("nineteenth", "twentieth", "twentyfirst") and len(sys.argv) == 2
    assert os.environ["GIT_NO_LAZY_FETCH"] == os.environ["GIT_NO_REPLACE_OBJECTS"] == "1"
    if sys.argv[1] == "build":
        build()
        controls()
    else:
        graph, = (r for r in read(PANEL / "graphs.csv") if r["view"] == "all" and r["issue"] == sys.argv[1])
        process(graph)
