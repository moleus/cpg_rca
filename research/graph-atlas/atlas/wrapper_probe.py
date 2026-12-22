"""Test one caller observation and one wrapper rule without changing graph structure."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from atlas.scope_probe import (
    DEST,
    MODES,
    Trace,
    Worker,
    by_key,
    compile_scopes,
    digest,
    manifest,
    observations,
    partition,
    read,
    sha,
    sources,
    wave,
    write,
)

CASE = "SYNAPSE-887"
PREFIX = "java/modules/core/src/main/java/org/apache/synapse/mediators/elementary/"
FILE = PREFIX + "EnrichMediator.java"
CALL = "target.insert(synCtx, sourceNodeList, synLog)"


def inputs():
    (evidence,) = [
        r
        for r in read(Path("results/synapse-effects.csv"))
        if r["issue"] == CASE and r["effect"] == "preserve_container"
    ]
    assert evidence["matched_lines"] == "2"
    source = by_key("eleventh-census")[CASE]
    files = sources(source)
    raw = files[FILE].decode()
    assert raw.count(CALL) == 1
    at = raw.index(CALL)
    assert raw.rindex('traceOrDebug("Start : Enrich mediator")') < at
    assert raw.index('traceOrDebug("End : Enrich mediator")') > at
    roots = observations(CASE, "all")
    assert len(roots["anchors"]) == 4 and not roots["stack"] and not roots["lines"]
    return files, roots


def call_binding(trace, files):
    raw = files[FILE].decode()
    targets = [
        v
        for (path, start, end, _), v in trace.calls.items()
        if path == FILE and raw[start:end] == CALL
    ]
    if not targets:
        return "absent"
    ((branch, target),) = targets
    if target in {"other", "unknown"}:
        return target
    return branch + (
        "_intended" if target == PREFIX + "Target.java:70-141 insert" else "_different"
    )


def compare(worker, files, roots, scope, wrapper):
    usual = Trace().visit(worker, files, roots)
    (caller,) = [
        k
        for k in usual.methods
        if k[0].startswith(FILE + ":") and k[0].endswith(" mediate")
    ]
    assert caller[1] == 1
    names = [name for name, _ in usual.methods]
    assert names.count(PREFIX + "Target.java:70-141 insert") == 1
    extra = {**roots, "anchors": list(dict.fromkeys([*roots["anchors"], caller[0]]))}
    if usual.methods[caller][0] & 1:
        extra = roots
    plus = usual if roots == extra else Trace().visit(worker, files, extra)
    assert plus.methods[caller][0] & 1
    assert usual.files == plus.files and usual.calls == plus.calls
    assert usual.stats["digest"] == plus.stats["digest"]
    assert usual.methods.keys() == plus.methods.keys()
    assert all(
        usual.methods[k][0] == plus.methods[k][0] for k in usual.methods if k != caller
    )
    rows = []
    for added, observation, t in [(0, roots, usual), (1, extra, plus)]:
        row = {
            "issue": CASE,
            "scope": scope,
            "wrapper": wrapper,
            "add_caller": added,
            "files": len(files),
            "methods": len(names),
            "graph": t.stats["digest"],
            "roots": sha(json.dumps(observation, sort_keys=True).encode()),
            "sites": digest(sorted(t.calls.items())),
            "caller_role": t.methods[caller][0],
            "call_binding": call_binding(t, files),
            "logs": t.stats.get("logs", 0),
        }
        for mode, value in zip(
            MODES, t.methods[PREFIX + "Target.java:70-141 insert", 1][1:], strict=True
        ):
            row[mode] = value
        rows.append(row)
    return rows


def enable(classes):
    main = classes / "Whole.java"
    body = main.read_text()
    rule = "LOG.contains(name.toLowerCase(Locale.ROOT))"
    assert body.count(rule) == 1
    main.write_text(body.replace(rule, rule + ' || name.equals("traceOrDebug")'))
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
        ],
        check=True,
    )


def run(classes):
    assert __debug__ and wave == "eleventh"
    os.environ.update(
        ATLAS_ORDER_ALL="1", GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1"
    )
    os.environ.pop("WHOLE_SWAP", None)
    os.environ.pop("WHOLE_PLACEBO", None)
    files, roots = inputs()
    scopes = {"together": files, "main": partition(files)["main"]}
    original = {r["scope"]: r for r in read(DEST / "graphs.csv") if r["issue"] == CASE}
    compile_scopes(classes)
    os.environ["WHOLE_CLASSES"] = str(classes)
    rows = []
    for wrapper in (0, 1):
        if wrapper:
            enable(classes)
        worker = Worker(heap=3072, cpus=1, extra=True)
        try:
            for name, group in scopes.items():
                reference = original[name]
                pair = compare(worker, group, roots, name, wrapper)
                assert manifest(group) == reference["manifest"]
                for r in pair:
                    assert (
                        r["graph"] == reference["graph"]
                        and r["sites"] == reference["sites"]
                    )
                if wrapper == 0:
                    assert pair[0]["logs"] == int(reference["logs"])
                else:
                    for current, baseline in zip(
                        pair, [r for r in rows if r["scope"] == name], strict=True
                    ):
                        for k in (
                            "roots",
                            "caller_role",
                            "call_binding",
                            "bothcall",
                            "deep_bothcall",
                        ):
                            assert current[k] == baseline[k]
                        assert current["logs"] >= baseline["logs"]
                rows.extend(pair)
        except BaseException:
            if worker.proc and worker.proc.poll() is None:
                worker.proc.kill()
                worker.proc.wait()
            raise
        finally:
            worker.close()
    write(DEST / "wrapper.csv", rows)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=sys.argv[2]) as d:
        run(Path(d))
