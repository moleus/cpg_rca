"""Rebuild from verified local inputs. All intermediate program data stay in work/."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import zipfile

from timed import run

HERE = Path(__file__).resolve().parent
BASE = "f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8"
JAVA_SOURCE = "commons-cli-1.5.0-sources.jar"
JOERN = "joern-cli-linux-x86_64.zip"
PINS = {
    JAVA_SOURCE: "ab59e7a5afa247587c30459b5184cb0f664baeb1e317e165323995783044ac79",
    JOERN: "1a7b16d649da0af58de4d5239ea13ad606259d63886e667fc1b9f496e91c2ee8",
}


def prepare(inputs, repo):
    for filename, pin in PINS.items():
        with (inputs / filename).open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != pin:
                raise ValueError(f"Bad checksum for {filename}")
    with zipfile.ZipFile(inputs / JAVA_SOURCE) as archive:
        assert hashlib.sha256(archive.read("META-INF/LICENSE.txt")).hexdigest() == \
            "c95bae1d1ce0235ecccd3560b772ec1efb97f348a79f0fbe0a634f0c2ccefe2c"
        sources = [f for f in archive.namelist() if f.endswith(".java")]
        assert len(sources) == 23
        archive.extractall("src", sources)
    subprocess.run(["unzip", "-q", inputs / JOERN], check=True)
    data = subprocess.check_output(["git", "-C", repo, "archive", BASE, "builder.py", "src/offline"])
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        archive.extractall("base", filter="data")


def measure(name, command):
    status = run(name + ".json", command)
    if status:
        raise RuntimeError(f"{name} exited with {status}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("inputs", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--repo", type=Path, default=HERE.parents[2])
    args = parser.parse_args()
    inputs, repo = args.inputs.resolve(), args.repo.resolve()
    args.work.mkdir()
    os.chdir(args.work)
    prepare(inputs, repo)
    os.environ["JAVA_TOOL_OPTIONS"] = "-XX:ActiveProcessorCount=4 -Xmx5g"
    measure("parse", ["joern-cli/joern-parse", "--language", "JAVASRC", "src", "-o", "cpg.bin"])
    measure("export", ["joern-cli/joern-export", "--repr", "all", "--format", "dot", "cpg.bin", "--out", "dot"])
    with open("oracle.tsv", "wb") as out:
        subprocess.run(["java", HERE / "Oracle.java", "src"], stdout=out, check=True)
    measure("ingest", [sys.executable, "-B", HERE / "ingest.py", "base"])
    measure("score", [sys.executable, "-B", HERE / "score.py", "base"])
    times = {key: json.loads(Path(key + ".json").read_text())
             for key in ["parse", "export", "ingest", "loader", "score"]}
    Path("times.json").write_text(json.dumps(times, indent=2) + "\n")
    for report in ["metrics.json", "sample.md"]:
        reference = HERE / "results" / report
        if reference.exists() and reference.read_bytes() != Path(report).read_bytes():
            raise ValueError(f"{report} differs from the saved run")
    print("Reports in", Path.cwd())


if __name__ == "__main__":
    main()
