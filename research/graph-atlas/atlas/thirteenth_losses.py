"""Audit duplicate diagnostics and localize JDO losses at the frozen file order."""

import csv
import gzip
import hashlib
import json
import os
import sys
from collections import Counter
from pathlib import Path

from whole.worker import Worker

from . import ninth_graph as graph
from .order_probe import Capture, compile_probe
from .report import by_key
from .target_paths import production_for


def diagnostics(key, stats):
    path = graph.dest / "graphs-all" / (key + ".all.tsv.gz")
    assert hashlib.sha256(path.read_bytes()).hexdigest() == stats["sha256"]
    codes = Counter()
    with gzip.open(path, "rb") as stream:
        for row in stream:
            if row.startswith(b"X\t"):
                _, code, count = row.split(b"\t")
                codes[code] += int(count)
    assert sum(codes.values()) == stats["diagnostics"] + stats["syntax"]
    return dict(
        issue=key,
        duplicate_diagnostics=codes[b"compiler.err.duplicate.class"],
        unbound_methods=stats["methods"] - stats["boundMethods"],
        uncertain_calls=stats.get("siteUncertain", 0),
        recovered=sum(stats.get(k, 0) for k in ("fromInitializer", "fromOuter", "fromLhs")),
        unbound_variables=sum(
            stats.get("var_" + name + "_unbound", 0)
            for name in ("local", "field", "parameter")
        ),
    )


def conflicts(key, case, ref, expected):
    capture = Capture()
    worker = Worker(heap=3072, cpus=1, extra=True, log_info=True)
    try:
        stats = worker.run(
            graph.sources(case), graph.observations(key, "all"),
            production_for(graph.wave, graph.prod), capture.record,
        )
    finally:
        worker.close()
    for col in (
        "digest", "nodes", "edges", "parsed", "methods", "boundMethods",
        "sourceInvocations", "siteSource", "siteOther", "siteUncertain",
        "unvisitedSites", "fromInitializer", "fromOuter", "fromLhs",
    ):
        assert ref.get(col, 0) == stats.get(col, 0), (key, col)
    files = {path for paths in capture.types.values() for path in paths}
    assert capture.duplicate_errors == expected["duplicate_diagnostics"]
    assert capture.unbound.total() == expected["unbound_methods"]
    recovered = capture.rescued()
    assert len(recovered) == expected["recovered"]
    return dict(
        issue=key,
        duplicate_types=len(capture.types),
        files=len(files),
        unbound=capture.unbound.total(),
        unbound_internal=sum(n for k, n in capture.unbound.items() if k[0] in files),
        recovered=len(recovered),
        recovered_internal=sum(k[0] in files for k in recovered),
        uncertain=stats["siteUncertain"],
        uncertain_internal=sum(
            k[0] in files and target == "unknown"
            for k, (_, target) in capture.calls.items()
        ),
    )


def main(mode):
    assert __debug__ and graph.wave == "thirteenth"
    assert mode in ("diagnostics", "jdo")
    assert not any(os.getenv(k) for k in ("WHOLE_SWAP", "WHOLE_PLACEBO", "ATLAS_ORDER_ALL"))
    census = by_key("thirteenth-census")
    assert len(census) == 91
    if mode == "jdo":
        classes = Path(os.environ["RUN"]) / "choice-hash" / "jdo"
        compile_probe(classes)
        os.environ["WHOLE_CLASSES"] = str(classes)
    output = []
    for key, case in sorted(census.items()):
        if mode == "jdo" and case["repo"] != "db-jdo":
            continue
        path = graph.dest / "graphs-all" / (key + ".all.json")
        ref = json.loads(path.read_bytes())
        assert ref["issue"] == key and ref["manifest"] == case["java_manifest_sha256"]
        result = diagnostics(key, ref)
        if mode == "jdo":
            result = conflicts(key, case, ref, result)
        output.append(result)
    assert len(output) == (3 if mode == "jdo" else 91)
    writer = csv.DictWriter(sys.stdout, fieldnames=output[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(output)


if __name__ == "__main__":
    main(sys.argv[2])
