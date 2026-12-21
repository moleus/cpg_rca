"""One unchanged and one site-tagged VariableCoverage projection per input and view."""

import csv
import gzip
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

from . import ninth_graph as graph
from .ninth import dest, wave
from .variable_census import classes, reconcile

observer = classes.parent / "tagged"
folder = dest / "sites"
assert __debug__ and wave == "fourteenth" and not os.getenv("WHOLE_PLACEBO")


def compile_observer():
    observer.mkdir(exist_ok=True, parents=True)
    for name in ("VariableGraph", "Coverage", "VariableCoverage", "Whole"):
        source = (
            Path("whole/VariableCoverage.java")
            if name == "VariableCoverage"
            else classes / (name + ".java")
        )
        text = source.read_text()
        if name == "VariableCoverage":
            assert text.count("final class VariableCoverage") == 1
            text = text.replace(
                "final class VariableCoverage", "class VariableCoverage"
            )
        if name == "Whole":
            assert text.count("new VariableCoverage(") == 1
            text = text.replace("new VariableCoverage(", "new FourteenthSites(")
            line = "rel[w]=how; q[tail++]=w;"
            assert text.count(line) == 1
            text = text.replace(
                line,
                line + " if (mode<2) ((FourteenthSites)this).selected(mode,w,v,e,how);",
            )
        (observer / (name + ".java")).write_text(text)
    subprocess.run(
        [
            "java",
            "-m",
            "jdk.compiler/com.sun.tools.javac.Main",
            "-proc:none",
            "-cp",
            observer,
            "-d",
            observer,
            *[
                observer / (n + ".java")
                for n in ("VariableGraph", "Coverage", "VariableCoverage", "Whole")
            ],
            *[
                Path("whole", n + ".java")
                for n in ("FourteenthSites", "Extra", "LoopLinks", "Placebo", "Detail")
            ],
        ],
        check=True,
    )


def fingerprint(directory):
    h = hashlib.sha256()
    for path in [
        Path(graph.__file__),
        Path("whole/worker.py"),
        Path("whole/source.py"),
        Path("atlas/target_paths.py"),
        Path("atlas/legacy-production.txt"),
        *sorted(directory.glob("*.class")),
    ]:
        h.update(hashlib.sha256(path.read_bytes()).digest())
    return h.hexdigest()


class Pair:
    def __init__(self, heap=3072):
        self.plain = graph.Worker(heap=heap, cpus=1, extra=True, log_info=True)
        self.tagged = graph.Worker(heap=heap, cpus=1, extra=True, log_info=True)
        self.output = None
        self.proof = None
        self.baseline = None

    def close(self):
        self.plain.close()
        self.tagged.close()

    def reference(self, files, seeds, prod):
        golden = hashlib.sha256()
        os.environ["WHOLE_CLASSES"] = str(classes)
        baseline = self.plain.run(files, seeds, prod, golden.update)
        reconcile(baseline)
        return baseline, golden.hexdigest()

    def run(self, files, seeds, prod, write):
        # The unmodified compiler is run independently. Only I records go
        # to a sidecar. Every other byte must equal the baseline stream.
        copy = hashlib.sha256()
        if self.baseline is None:
            baseline, golden = self.reference(files, seeds, prod)
        else:
            baseline, golden = self.baseline
        os.environ["WHOLE_CLASSES"] = str(observer)

        def consume(raw):
            if raw.startswith(b"I\t"):
                self.output(raw)
            else:
                write(raw)
                copy.update(raw)

        stats = self.tagged.run(files, seeds, prod, consume)
        assert golden == copy.hexdigest() and baseline == stats
        reconcile(stats)
        self.proof = copy.hexdigest()
        return stats


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(worker, row, mode, base_tag, tag):
    issue = row["issue"]
    path = folder / mode / (issue + ".tsv.gz")
    info = folder / mode / (issue + ".json")
    projection = dest / ("graphs-" + mode) / (issue + ".all.tsv.gz")
    meta = projection.with_name(issue + ".all.json")
    if info.exists() and path.exists() and meta.exists() and projection.exists():
        receipt = json.loads(info.read_bytes())
        if (
            receipt.get("parser") == worker.parser_sha
            and receipt["version"] == tag
            and receipt["stock"] == base_tag
            and receipt["tags_sha256"] == sha(path)
            and receipt["projection_sha256"] == sha(projection)
            and receipt["metadata_sha256"] == sha(meta)
        ):
            data = graph.build(None, row, mode, tag)
            assert receipt["digest"] == data["digest"]
            assert receipt["stock_raw_sha256"] == worker.baseline[1]
            return
    if meta.exists():
        # An interrupted sidecar can leave a complete graph without its proof.
        meta.replace(info.with_suffix(".pending"))
    tmp = path.with_suffix(".writing")
    with (
        tmp.open("wb") as stream,
        gzip.GzipFile(
            filename="", fileobj=stream, mode="wb", mtime=0, compresslevel=3
        ) as out,
    ):
        worker.output = out.write
        worker.proof = None
        data = graph.build(worker, row, mode, tag)
        assert (
            worker.proof
            and data["version"] == tag
            and sha(projection) == data["sha256"]
        )
    tmp.replace(path)
    proof = {
        "issue": issue,
        "view": mode,
        "digest": data["digest"],
        "version": tag,
        "stock": base_tag,
        "parser": worker.parser_sha,
        "projection_sha256": data["sha256"],
        "stock_raw_sha256": worker.proof,
        "tags_sha256": sha(path),
        "metadata_sha256": sha(meta),
    }
    tmp = info.with_suffix(".writing")
    tmp.write_text(json.dumps(proof, sort_keys=True))
    tmp.replace(info)


def run_group(jobs, mode, parser):
    # The binary fingerprints below cover the unchanged and instrumented
    # lab classes. Record the runtime parser separately for each projection.
    assert not os.getenv("JAVA_TOOL_OPTIONS")
    if parser:
        os.environ["JAVA_TOOL_OPTIONS"] = "--patch-module=jdk.compiler=" + str(parser)
    try:
        project(jobs, mode, parser)
    finally:
        os.environ.pop("JAVA_TOOL_OPTIONS", None)


def main():
    mode = sys.argv[2]
    if mode == "build":
        compile_observer()
        print("stock", fingerprint(classes), "tagged", fingerprint(observer))
        return
    assert mode in ("all", "prior")
    assert (observer / "FourteenthSites.class").is_file()
    (folder / mode).mkdir(exist_ok=True, parents=True)
    rows = graph.by_key("fourteenth-census")
    assert (
        len(rows) == 466
        and sum(int(r["regular_java"]) for r in rows.values()) == 575415
    )
    subset = set(sys.argv[3:])
    assert subset <= {r["repo"] for r in rows.values()}
    # Each lane runs the unchanged JVM, then closes it before starting
    # the observer. Shard by manifest position only, never by outcomes.
    lane = int(os.getenv("FOURTEENTH_LANE", "0"))
    lanes = int(os.getenv("FOURTEENTH_LANES", "1"))
    assert 0 <= lane < lanes
    jobs = [
        r
        for i, r in enumerate(rows.values())
        if i % lanes == lane and (not subset or r["repo"] in subset)
    ]
    with (dest / "parser.csv").open() as f:
        census = {r["issue"]: int(r["assertions"]) for r in csv.DictReader(f)}
    assert rows.keys() == census.keys()
    for recovery in (True, False):
        chunk = [row for row in jobs if bool(census[row["issue"]]) == recovery]
        if chunk:
            run_group(chunk, mode, classes.parent / "parser-fix" if recovery else None)


def project(jobs, mode, parser):
    tag = fingerprint(observer)
    base_tag = fingerprint(classes)
    parser_sha = "stock"
    if parser:
        [patch] = parser.rglob("*.class")
        assert patch.name == "VirtualParser$VirtualScanner.class"
        parser_sha = sha(patch)
    worker = Pair()
    worker.parser_sha = parser_sha
    cache = folder / ("reference-" + mode)
    cache.mkdir(exist_ok=True, parents=True)
    try:
        baselines = {}
        for row in jobs:
            key = row["issue"]
            path = cache / (key + ".json")
            seeds = graph.observations(key, mode)
            identity = {
                "issue": key,
                "version": base_tag,
                "parser": parser_sha,
                "manifest": row["java_manifest_sha256"],
                "roots": hashlib.sha256(
                    json.dumps(seeds, sort_keys=True).encode()
                ).hexdigest(),
            }
            data = json.loads(path.read_bytes()) if path.is_file() else {}
            if data.get("identity") != identity:
                stats, digest = worker.reference(
                    graph.sources(row), seeds, graph.production_for(wave, graph.prod)
                )
                assert stats["parsed"] == int(row["regular_java"])
                data = {"identity": identity, "stats": stats, "sha256": digest}
                tmp = path.with_suffix(".writing")
                tmp.write_text(json.dumps(data, sort_keys=True))
                tmp.replace(path)
            baselines[key] = (data["stats"], data["sha256"])
            print(key, mode, "stock", data["stats"]["parsed"], flush=True)
        worker.plain.close()
        for row in jobs:
            worker.baseline = baselines[row["issue"]]
            snapshot(worker, row, mode, base_tag, tag)
    finally:
        worker.close()


if __name__ == "__main__":
    main()
