"""Re-run the same compiler, supplying only a missing type name for two Knox snapshots."""

import hashlib
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

RECOVER = {"KNOX-3519", "KNOX-3252"}
LEVEL = b"package org.apache.logging.log4j; public class Level {}\n"


def make_signature(parent):
    path = parent / "type-only"
    path.mkdir()
    source = path / "Level.java"
    source.write_bytes(LEVEL)
    subprocess.run(
        [
            "java",
            "-XX:ActiveProcessorCount=1",
            "-m",
            "jdk.compiler/com.sun.tools.javac.Main",
            "-proc:none",
            "-g:none",
            "-d",
            path,
            source,
        ],
        check=True,
    )
    return path


def main():
    from . import ninth_graph as graph

    assert graph.wave == "eleventh" and __debug__ and os.getenv("WHOLE_PLACEBO") != "1"
    classes = Path(os.environ["RUN"]) / "classes"
    fingerprint = hashlib.sha256()
    for path in [
        Path(graph.__file__),
        Path("whole/worker.py"),
        Path("whole/source.py"),
        *sorted(classes.glob("*.class")),
    ]:
        fingerprint.update(hashlib.sha256(path.read_bytes()).digest())
    mode = sys.argv[2]
    assert mode in ("prior", "all")
    cases = [r for r in graph.by_key("eleventh-census").values() if r["repo"] == "knox"]
    assert len(cases) == 39 and RECOVER <= {r["issue"] for r in cases}
    with TemporaryDirectory(dir=graph.dest) as scratch:
        signature = make_signature(Path(scratch))
        typed = fingerprint.copy()
        typed.update(hashlib.sha256(LEVEL).digest())
        typed.update(
            hashlib.sha256(
                (signature / "org/apache/logging/log4j/Level.class").read_bytes()
            ).digest()
        )
        for recovery in (True, False):
            worker = graph.Worker(
                heap=3072,
                cpus=1,
                extra=True,
                signatures=signature if recovery else None,
            )
            version = (typed if recovery else fingerprint).hexdigest()
            try:
                for r in cases:
                    if (r["issue"] in RECOVER) != recovery:
                        continue
                    data = graph.build(worker, r, mode, version)
                    assert (
                        data["parsed"] == int(r["regular_java"])
                        and data["version"] == version
                    )
                    if recovery:
                        print(r["issue"], mode, data["digest"], flush=True)
            finally:
                worker.close()


if __name__ == "__main__":
    main()
