"""Rebuild the measurements in an unused directory, compare with the saved run."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def run(*args, **kw):
    subprocess.run(args, check=True, **kw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="new directory outside fixture/")
    parser.add_argument("--repo", type=Path, help="optional checkout for the projection test")
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled")
    out = args.out.resolve()
    if out.is_relative_to(Path("fixture").resolve()):
        raise ValueError("Keep the frontend input separate")
    out.mkdir()
    with tempfile.TemporaryDirectory(dir=".") as name:
        work = Path(name).resolve()
        source = "fixture/Calls.java"
        shutil.copy("Extract.scala", work)
        graph = work / "graph.json"
        # Phase 1. Only Java fixture source and Joern are available to the ranker.
        env = os.environ.copy()
        env.setdefault("COURSIER_REPOSITORIES",
                       "https://repo.maven.apache.org/maven2|https://repo.gradle.org/gradle/libs-releases")
        run("scala-cli", "run", work / "Extract.scala", "--server=false", "--jvm", "system",
            "--suppress-outdated-dependency-warning", "--", Path("fixture").resolve(), graph, env=env)
        run(sys.executable, "candidates.py", graph, out)
        if args.repo:
            run(sys.executable, "repo_check.py", args.repo, out)

        # Phase 2. Java compiler attribution and independently observed execution.
        classes = work / "classes"
        classes.mkdir()
        run("java", "-m", "jdk.compiler/com.sun.tools.javac.Main",
            "-proc:none", "-source", "21", "-target", "21", "-d", classes,
            source, "Oracle.java", "Observe.java")
        with (out / "javac.tsv").open("w") as f:
            run("java", "-cp", classes, "Oracle", source, stdout=f)
        with (out / "observed.tsv").open("w") as f, (out / "bridges.txt").open("w") as b:
            run("java", "-cp", classes, "probe.Observe", stdout=f, stderr=b)
        run(sys.executable, "score.py", out)

    for path in sorted(Path("results").iterdir()):
        if path.read_bytes() != (out / path.name).read_bytes():
            raise AssertionError(f"Different output in {path.name}. Inspect {out} for drift.")
    print("All saved outputs reproduced byte for byte.")


if __name__ == "__main__":
    main()
