"""Trace pre-fix pool fields from construction to their readers, including unreachable nodes."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from whole.cuts43 import CLASSES, PANEL, RESULTS, build, engine, read, save

OUT = RESULTS / "origins51"
POOL = "java.util.concurrent.ThreadPoolExecutor"
COLUMNS = [
    "factory",
    "call",
    "write",
    "field",
    "read",
    "declaration",
    "use",
    "writer",
    "reader",
    "call_depth",
    "write_depth",
    "field_depth",
    "read_depth",
    "persistent",
    "production",
    "path",
]


def compile_probe():
    build()
    main = CLASSES / "Whole.java"
    source = main.read_text()
    assert source.count("new FlowCuts(") == 1
    main.write_text(source.replace("new FlowCuts(", "new FieldOrigins51("))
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
            "whole/PoolProbe51.java",
            "whole/FieldOrigins51.java",
        ],
        check=True,
    )


def runtime():
    import csv

    raw = subprocess.check_output(
        [
            "java",
            "-Xmx128m",
            "-XX:ActiveProcessorCount=1",
            "-cp",
            CLASSES,
            "PoolProbe51",
        ],
        text=True,
    )
    records = list(csv.DictReader(raw.splitlines()))
    pools = {r["factory"] for r in records if r["runtime"] == r["error"] == POOL}
    assert len(records) == 5 and pools == {"newFixedThreadPool", "newCachedThreadPool"}
    save(OUT / "jdk.csv", records)
    return pools


def inspect(files, seeds, product, pools, heap):
    records, methods = [], {}

    def observe(line):
        if line.startswith(b"POOL51\t"):
            fields = line.rstrip(b"\n").decode().split("\t")[1:]
            records.append(
                {
                    k: v if k in ("path", "factory") else int(v)
                    for k, v in zip(COLUMNS, fields, strict=True)
                }
            )
        if line.startswith(b"R\t"):
            _, idx, method, _ = line.split(b"\t", 3)
            assert int(idx) not in methods
            methods[int(idx)] = hashlib.sha256(method).hexdigest()

    worker = engine.Worker(heap=heap, cpus=2, extra=True, log_info=True)
    try:
        stats = worker.run(files, seeds, product, observe)
    except BaseException:
        if worker.proc is not None and worker.proc.poll() is None:
            worker.proc.kill()
            worker.proc.wait()
        raise
    finally:
        worker.close()
    assert stats["origin_seen"] == stats["extra_deep_receiver_nodes"]
    assert len(methods) == stats["methods"]
    for row in records:
        i = row["reader"]
        assert row["path"] in files and (not i or i in methods)
        row["path"] = hashlib.sha256(row["path"].encode()).hexdigest()
        row["reader_key"] = methods.get(i, "")
        row["match"] = int(row["factory"] in pools)
        row["flag"] = int(
            bool(i and row["production"] and row["persistent"] and row["match"])
        )
        if row["read_depth"] >= 0:
            assert 0 <= row["field_depth"] <= row["read_depth"] + 1
            assert 0 <= row["write_depth"] <= row["field_depth"] + 1
            assert 0 <= row["call_depth"] <= row["write_depth"] + 1
    return stats, records


def controls(pools):
    src = b"""import java.util.concurrent.*;
class A {
    ExecutorService pool=Executors.newFixedThreadPool(2);
    transient ExecutorService tmp=Executors.newCachedThreadPool();
    static ExecutorService shared=Executors.newCachedThreadPool();
    ExecutorService other=Executors.newSingleThreadExecutor();
    void warn(Object item) {}
    void read(){warn(pool);warn(tmp);warn(shared);warn(other);}
    void shadow(){int pool=1;warn(pool);}
}
class B {
    ExecutorService pool=Executors.newFixedThreadPool(1);
    void missing(){pool.shutdown();}
}
"""
    _, rows = inspect(
        {"A.java": src}, {"anchors": ["A.java:8-8 read"]}, lambda _: True, pools, 512
    )
    assert len(rows) == 5 and sum(r["flag"] for r in rows) == 2
    by_line = {r["declaration"]: r for r in rows}
    assert by_line[3]["flag"] and by_line[12]["flag"] and not by_line[12]["writer"]
    assert [by_line[3][k + "_depth"] for k in ("read", "field", "write", "call")] == [
        1,
        2,
        3,
        4,
    ]
    assert by_line[12]["read_depth"] == -1 and by_line[12]["write_depth"] == -1
    assert (
        not by_line[4]["persistent"]
        and not by_line[5]["persistent"]
        and not by_line[6]["match"]
    )


def replay(pools):
    selected = [
        r for r in read(Path("results/serialization51.csv")) if int(r["thread_pool"])
    ]
    (signal,) = selected
    issue = signal["issue"]
    assert signal["wave"] == engine.wave == "seventeenth"
    case = engine.by_key(engine.wave + "-census")[issue]
    (g,) = [
        r
        for r in read(PANEL / "graphs.csv")
        if r["view"] == "all" and r["issue"] == issue
    ]
    assert (
        g["parent"] == case["parent"] and g["manifest"] == case["java_manifest_sha256"]
    )
    seeds = engine.observations(issue, "all")
    assert (
        hashlib.sha256(json.dumps(seeds, sort_keys=True).encode()).hexdigest()
        == g["roots_sha256"]
    )
    stats, rows = inspect(
        engine.sources(case),
        seeds,
        engine.production_for(engine.wave, engine.prod),
        pools,
        4096,
    )
    for k in (
        "digest",
        "parsed",
        "methods",
        "boundMethods",
        "edges",
        "nodes",
        "boundAccess",
        "unboundAccess",
        "edge_use",
        "edge_load",
        "edge_store",
        "sourceInvocations",
        "varSyntax",
        "diagnostics",
        "syntax",
        "logs",
        "frameCalls",
        "exactFrameNodes",
        "extra_deep_receiver_nodes",
    ):
        assert str(stats.get(k, 0)) == (g[k] or "0"), k
    selected = {r["reader"] for r in rows if r["flag"]}
    save(OUT / "chains.csv", [dict(issue=issue, **r) for r in rows])
    summary = {
        "issue": issue,
        "graph": g["digest"],
        "files": g["parsed"],
        "methods": g["methods"],
        "readers": len(selected),
        "selected_digest": hashlib.sha256(
            json.dumps(sorted(selected)).encode()
        ).hexdigest(),
    }
    for kind in ("instance", "static"):
        for feature in ("total", "outside", "loaded", "method", "observed"):
            key = "origin_" + kind + "_" + feature
            summary[key] = stats.get(key, 0)
    save(OUT / "counts.csv", [summary])
    labels = [
        r for r in read(Path("results/panel-route-edits.csv")) if r["issue"] == issue
    ]
    save(
        OUT / "edits.csv",
        [
            {
                "issue": issue,
                "id": r["id"],
                "registered": r["registered"],
                "role": r["role"],
                "selected": int(int(r["id"]) in selected),
                "group_size": len(selected),
            }
            for r in labels
        ],
    )


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:] in (["build"], ["verify"])
    if sys.argv[1] == "build":
        assert not OUT.exists()
        compile_probe()
    else:
        assert all(
            (OUT / (name + ".csv")).is_file()
            for name in ("jdk", "chains", "counts", "edits")
        )
    factories = runtime()
    controls(factories)
    replay(factories)
