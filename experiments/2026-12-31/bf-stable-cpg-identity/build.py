"""Compile each staged input and call the published Joern entry points in fresh JVMs."""
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import time
from inputs import DATASETS, RUNS, digest, layout, sources, tree_hash, variant

JAVA = ["java", "-XX:ActiveProcessorCount=4", "-Xmx3g"]
FRONTEND = "io.joern.javasrc2cpg.Main"
EXPORT = "io.joern.joerncli.JoernExport"


def invoke(folder, name, args):
    log = folder / (name + ".log")
    start = time.perf_counter()
    with log.open("wb") as stream:
        proc = subprocess.Popen(JAVA + list(map(str, args)), stdout=stream, stderr=stream)
        _, code, usage = os.wait4(proc.pid, 0)
        proc.returncode = os.waitstatus_to_exitcode(code)
    if proc.returncode:
        raise RuntimeError(log.read_text()[-2500:])
    return {name + "_ms": round(1000 * (time.perf_counter() - start), 2),
            name + "_rss_kib": usage.ru_maxrss}


def build(work, runs=RUNS, output="builds.json"):
    assert __debug__ and sys.platform == "linux"
    cp = (work / "classpath").read_text().strip()
    lock = "".join(f"{digest(Path(p).read_bytes())}  {Path(p).name}\n"
                   for p in cp.split(os.pathsep))
    if lock != Path("runtime.sha256").read_text():
        raise ValueError("Joern runtime mismatch")
    version = subprocess.check_output(["java", "-version"], stderr=subprocess.STDOUT)
    stats = dict(java=version.decode().splitlines()[:2], python=platform.python_version(),
                 architecture=platform.machine(), classpath_sha256=digest(lock.encode()),
                 runs={})
    for dataset in DATASETS:
        original = sources(dataset, work / "csv.jar")
        stats["runs"][dataset] = {}
        for run in runs:
            print(dataset, run, flush=True)
            out = work / dataset / run
            out.mkdir(parents=True, exist_ok=False)
            root = work / dataset / ("alt-root" if run == "moved" else "src")
            root.mkdir()
            data, _ = variant(original, run)
            paths = layout(data, run)
            for name, file in paths.items():
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data[file])
            row = dict(source_sha256=tree_hash(data), files=len(paths),
                       creation_sha256=digest(json.dumps(list(paths)).encode()))
            row.update(invoke(out, "compile", ["-m", "jdk.compiler/com.sun.tools.javac.Main",
                       "-proc:none", "-d", out / "classes", *(root / f for f in paths)]))
            cpg = out / "cpg.bin"
            row.update(invoke(out, "parse", ["-cp", cp, FRONTEND, "--delombok-mode",
                                            "no-delombok", "--output", cpg, root]))
            row["frontend_sha256"] = digest(cpg.read_bytes())
            row.update(invoke(out, "export", ["-cp", cp, EXPORT, "--repr", "all",
                                        "--format", "graphson", "--out", out / "export", cpg]))
            blob = (out / "export/export.json").read_bytes()
            row.update(graphson_sha256=digest(blob), graphson_bytes=len(blob))
            match = re.search(r"exported (\d+) nodes, (\d+) edges", (out / "export.log").read_text())
            row["nodes"], row["edges"] = map(int, match.groups())
            root.rename(out / "snapshot")
            stats["runs"][dataset][run] = row
            (work / output).write_text(json.dumps(stats, indent=2) + "\n")
            print(row["nodes"], row["edges"], row["parse_ms"], row["export_ms"], flush=True)


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve())
