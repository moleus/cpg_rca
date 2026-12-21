"""Reconstruct the archived all-root graphs for the fixed 153 and 79 cohorts."""

import csv
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from . import alternative_run as ar

WAVES = ("ninth", "tenth", "eleventh", "twelfth", "thirteenth", "fourteenth")
BASE = Path("whole/results")
sizes = dict(zip(WAVES, (32, 41, 45, 26, 9, 79), strict=True))


def tables(wave, name="all-audit"):
    with (BASE / wave / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def primary(wave):
    meta = {r["issue"]: r for r in tables(wave, "eligibility")}
    batch = []
    for r in tables(wave):
        m = meta[r["issue"]]
        for col in ("repo", "primary", "strict", "gold", "scope"):
            assert r[col] == m[col]
        if r["primary"] == "1":
            assert r["strict"] == "1"
            batch.append(r["issue"])
    assert len(set(batch)) == len(batch) == sizes[wave]
    return batch


def legacy_build():
    # Earlier releases used Whole directly. Change only the base class in scratch.
    path = ar.out / "legacy"
    path.mkdir(exist_ok=True)
    s = Path("whole/Alternatives.java").read_text()
    assert s.count("extends VariableCoverage") == 1
    (path / "Alternatives.java").write_text(
        s.replace("extends VariableCoverage", "extends Whole")
    )
    subprocess.run(
        [
            "java",
            "-m",
            "jdk.compiler/com.sun.tools.javac.Main",
            "-proc:none",
            "-cp",
            path,
            "-d",
            path,
            ar.classes / "VariableGraph.java",
            ar.classes / "Whole.java",
            path / "Alternatives.java",
            "whole/Extra.java",
            "whole/Detail.java",
            "whole/Placebo.java",
        ],
        check=True,
    )


def check_graph(rec, meta, summary):
    s = rec["stats"]
    for field in (
        "digest",
        "methods",
        "nodes",
        "edges",
        "parsed",
        "logs",
        "frameCalls",
        "sourceInvocations",
        "unvisitedSites",
        "edge_argument",
        "edge_return",
        "diagnostics",
        "syntax",
        "siteSource",
        "siteOther",
        "siteUncertain",
    ):
        assert str(s.get(field, 0)) == meta[field] == str(summary.get(field, 0)), (
            meta["issue"],
            field,
            s.get(field, 0),
            meta[field],
        )
    assert meta["manifest"] == summary["manifest"]
    assert meta["roots_sha256"] == summary["roots_sha256"]


def run(wave, heap, subset, *, kept=None, output=None):
    from . import ninth_graph as graph

    assert wave == graph.wave
    keys = primary(wave)
    if wave == "fourteenth":
        keys.append("DRILL-1058")  # position check only, no evaluation
    if subset:
        assert set(subset) <= set(keys)
        keys = [k for k in keys if k in subset]
    cases = graph.by_key(wave + "-census")
    meta = {r["issue"]: r for r in tables(wave, "graphs") if r["view"] == "all"}
    assert (kept is None) == (output is None)
    records = ar.pairs(False) if kept is None else kept
    folder = (ar.out if output is None else output) / wave
    folder.mkdir(exist_ok=True, parents=True)
    legacy = wave in graph.LEGACY
    if legacy:
        ar.classes = ar.out / "legacy"
    os.environ["WHOLE_CLASSES"] = str(ar.classes)
    tag = ar.fingerprint()
    recovery = set()
    assert not os.getenv("JAVA_TOOL_OPTIONS")
    if wave == "fourteenth":
        recovery = {r["issue"] for r in tables(wave, "parser") if int(r["assertions"])}
    for fix in (False, True):
        group = [k for k in keys if (k in recovery) == fix]
        if not group:
            continue
        parser = "stock"
        if fix:
            path = Path(os.environ["ALT_PARSER"])
            [patch] = path.rglob("*.class")
            parser = ar.sha(patch.read_bytes())
            assert patch.name == "VirtualParser$VirtualScanner.class"
            os.environ["JAVA_TOOL_OPTIONS"] = "--patch-module=jdk.compiler=" + str(
                path.resolve()
            )
        worker = graph.Worker(heap=heap, cpus=1, log_info=not legacy)
        try:
            for k in group:
                start = time.monotonic()
                row = cases[k]
                summary = json.loads(
                    (graph.dest / "graphs-all" / (k + ".all.json")).read_bytes()
                )
                seeds = graph.observations(k, "all")
                assert (
                    ar.sha(json.dumps(seeds, sort_keys=True).encode())
                    == summary["roots_sha256"]
                )
                assert summary["manifest"] == row["java_manifest_sha256"]
                assert (
                    summary["parent"] == row["parent"]
                    and summary["tree"] == row["tree"]
                )
                if wave == "fourteenth":
                    receipt = json.loads(
                        (graph.dest / "sites/all" / (k + ".json")).read_bytes()
                    )
                    assert receipt["parser"] == parser
                stamp = ar.sha(
                    json.dumps(
                        [summary, records[k], tag, parser], sort_keys=True
                    ).encode()
                )
                saved = ar.get(folder, k, stamp)
                if saved is None:
                    files = graph.sources(row)
                    capture = ar.Capture(records[k])
                    stats = worker.run(
                        files,
                        ar.seeds_for(seeds, records[k], False),
                        graph.production_for(wave, graph.prod),
                        capture,
                    )
                    rec = capture.finish(stats, files)
                    check_graph(rec, meta[k], summary)
                    rec.update(
                        issue=k,
                        stamp=stamp,
                        classes=tag,
                        parser=parser,
                        manifest=row["java_manifest_sha256"],
                        roots=meta[k]["roots_sha256"],
                    )
                    ar.put(folder, k, rec, capture)
                    del files, capture
                    saved = ar.get(folder, k, stamp)
                    assert saved == rec
                check_graph(saved, meta[k], summary)
                print(
                    wave,
                    k,
                    saved["stats"]["methods"],
                    saved["stats"]["pairRoots"],
                    round(time.monotonic() - start, 2),
                    flush=True,
                )
        finally:
            worker.close()
            os.environ.pop("JAVA_TOOL_OPTIONS", None)


if __name__ == "__main__":
    if sys.argv[1] == "build":
        legacy_build()
    else:
        run(os.environ["ATLAS_INTAKE"], int(sys.argv[2]), sys.argv[3:])
