"""Replay competing top-level declarations without dropping any file or pooling path fragments."""

import json
import os
import subprocess
import sys
from collections import Counter, defaultdict
from hashlib import sha256

from whole.cuts43 import CLASSES, PANEL, RESULTS, build, engine, read, save

OUT = RESULTS / "rotate53"
REORDER = """
        List<JavaFileObject> initial=new ArrayList<>(units);
        var index=new HashMap<String,Integer>();
        for (int i=0;i<units.size();i++) index.put(units.get(i).getName(),i);
        var used=new HashSet<String>();
        for (String line:java.nio.file.Files.readAllLines(java.nio.file.Path.of(System.getenv("ROTATE53")))) {
            var names=line.split("\\t");
            var slots=new ArrayList<Integer>();
            for (String name:names) {
                if (!used.add(name)) throw new IllegalStateException(name);
                slots.add(index.get(name));
            }
            Collections.sort(slots);
            for (int i=0;i<names.length;i++) units.set(slots.get(i),initial.get(index.get(names[i])));
        }
        if (!new HashSet<>(units).equals(new HashSet<>(initial))) throw new IllegalStateException("paths");
"""
BIND = """
            var bound53=new HashSet<>(g.methodElements.values());
            for (int i=1;i<g.methods.size();i++) if (!bound53.contains(i)) out.println("UNBOUND53\\t"+i);
"""


def compile_probe():
    build()
    main = CLASSES / "Whole.java"
    code = main.read_text()
    for a, b in (
        ("new FlowCuts(", "new VariableCoverage("),
        (
            "var compiler=ToolProvider.getSystemJavaCompiler();",
            REORDER + "var compiler=ToolProvider.getSystemJavaCompiler();",
        ),
        ("g.bindMethods();", "g.bindMethods();" + BIND),
    ):
        assert code.count(a) == 1
        code = code.replace(a, b)
    main.write_text(code)
    subprocess.run(
        [
            "java",
            "-Xmx512m",
            "-XX:ActiveProcessorCount=2",
            "-m",
            "jdk.compiler/com.sun.tools.javac.Main",
            "-proc:none",
            "-cp",
            CLASSES,
            "-d",
            CLASSES,
            main,
        ],
        check=True,
    )


def inspect(files, seeds, product, groups, j):
    order = CLASSES / "slots.tsv"
    names = []
    for group in groups:
        t = j % len(group)
        names.append("\t".join(group[t:] + group[:t]) + "\n")
    order.write_text("".join(names))
    os.environ["ROTATE53"] = str(order)
    missing, methods, depths, ordinal = set(), {}, {}, Counter()
    col = None

    def observe(line):
        nonlocal col
        if line.startswith(b"UNBOUND53\t"):
            i = int(line.split()[1])
            assert i not in missing
            missing.add(i)
        elif line.startswith(b"R\t"):
            _, idx, method, *fields = line.split(b"\t")
            n = int(idx)
            ordinal[method] += 1
            key = (method, ordinal[method])
            assert n == len(methods) + 1
            methods[n] = (key, int(fields[6]))
        elif line.startswith(b"Z\t"):
            _, idx, *values = line.split()
            n = int(idx)
            if n == 0:
                assert col is None
                col = (values.index(b"deep_receiver"), values.index(b"deep_bothcall"))
            else:
                assert n not in depths
                depths[n] = tuple(int(values[p]) for p in col)

    worker = engine.Worker(heap=3072, cpus=1, extra=True, log_info=True)
    try:
        stats = worker.run(files, seeds, product, observe)
    except BaseException:
        if worker.proc is not None and worker.proc.poll() is None:
            worker.proc.kill()
            worker.proc.wait()
        raise
    finally:
        worker.close()
    assert (
        col is not None
        and depths.keys() <= methods.keys()
        and missing <= methods.keys()
    )
    assert len(methods) == stats["methods"] == stats["boundMethods"] + len(missing)
    snapshot = {
        key: (n, role, int(n not in missing), *depths.get(n, (-1, -1)))
        for n, (key, role) in methods.items()
    }
    assert len(snapshot) == len(methods)
    return stats, snapshot, sha256(order.read_bytes()).hexdigest()


def replay(issue):
    assert (issue, engine.wave) in (
        ("THRIFT-517", "nineteenth"),
        ("MPLUGIN-452", "twentyfirst"),
    )
    assert not os.getenv("JAVA_TOOL_OPTIONS")
    prefix = RESULTS / "cuts43" / engine.wave
    (g,) = [
        r
        for r in read(PANEL / "graphs.csv")
        if r["view"] == "all" and r["issue"] == issue
    ]
    source = engine.by_key(engine.wave + "-census")[issue]
    assert (
        source["parent"] == g["parent"]
        and source["java_manifest_sha256"] == g["manifest"]
    )
    files = engine.sources(source)
    seeds = engine.observations(issue, "all")
    assert (
        sha256(json.dumps(seeds, sort_keys=True).encode()).hexdigest()
        == g["roots_sha256"]
    )
    paths = defaultdict(set)
    for r in read(prefix / "conflicts.csv"):
        if r["issue"] == issue:
            assert r["path"] in files and not set("\t\n\r") & set(r["path"])
            paths[r["name"]].add(r["path"])
    groups = [sorted(paths[name]) for name in sorted(paths)]
    assert min(map(len, groups)) >= 2 and sum(map(len, groups)) == len(
        set().union(*paths.values())
    )
    runs = []
    samples = defaultdict(list)
    product = engine.production_for(engine.wave, engine.prod)
    for j in range(max(map(len, groups))):
        stats, now, schedule = inspect(files, seeds, product, groups, j)
        if j == 0:
            baseline = now
            for key in (
                "digest",
                "methods",
                "boundMethods",
                "parsed",
                "nodes",
                "edges",
                "diagnostics",
                "extra_deep_receiver_nodes",
            ):
                assert str(stats[key]) == g[key], key
            actual = {v[0] for v in now.values() if not v[2]}
            assert actual == {
                int(r["id"])
                for r in read(prefix / "unbound.csv")
                if r["issue"] == issue
            }
        assert now.keys() == baseline.keys() and len(files) == stats["parsed"]
        row = {
            "issue": issue,
            "round": j,
            "groups": len(groups),
            "slots": sum(map(len, groups)),
            "schedule": schedule,
            **{
                k: stats[k]
                for k in (
                    "digest",
                    "parsed",
                    "methods",
                    "boundMethods",
                    "siteSource",
                    "diagnostics",
                )
            },
        }
        for name, i in (("symbol", 2), ("data", 3), ("call", 4)):
            row[name + "Gain"] = sum(v[i] > 0 >= baseline[k][i] for k, v in now.items())
            row[name + "Loss"] = sum(v[i] <= 0 < baseline[k][i] for k, v in now.items())
        for k, (_, role, *v) in now.items():
            assert role == baseline[k][1]
            samples[k].append(v)
        runs.append(row)
    save(OUT / (issue + "-runs.csv"), runs)
    labels = {
        int(r["id"]): r
        for r in read(PANEL / "evaluation/edits.csv")
        if r["issue"] == issue
    }
    changes = []
    for k, (i, role, b, d, c) in baseline.items():
        target = labels.pop(i, None)
        if target:
            assert (d, c) == (
                int(target["deep_receiver"]),
                int(target["deep_bothcall"]),
            )
        seq = samples[k]
        if target or role or not b or any(x != seq[0] for x in seq):
            row = {
                "issue": issue,
                "id": i,
                "role": role,
                "direct": int(target is not None),
                "key": sha256(k[0]).hexdigest(),
                "ordinal": k[1],
                "repetitions": len(seq),
            }
            for n, name in enumerate(("bound", "data", "call")):
                row[name] = " ".join(str(x[n]) for x in seq)
            changes.append(row)
    assert not labels
    save(OUT / (issue + "-methods.csv"), changes)


if __name__ == "__main__":
    assert __debug__ and len(sys.argv) == 3 and sys.argv[1] in ("build", "verify")
    case = sys.argv[2]
    targets = [OUT / (case + "-" + name + ".csv") for name in ("methods", "runs")]
    if sys.argv[1] == "build":
        assert not any(p.exists() for p in targets)
        compile_probe()
    else:
        assert all(p.exists() for p in targets)
    replay(case)
