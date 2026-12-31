"""Extract exactly the three public revisions and prepare one whole, unmodified release."""
import hashlib
import io
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tarfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
BASE = "f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8"
AC = "a1e10cbe2edeefa959b68ad527642ea126b542de"
AD = "9a836ee63c1b1b822f5ffe0fe64665d1b8534f28"
PRE = "experiments/2026-12-31/"
PATCH = "f497bfabf89ba3b5469b33cbe83e775ed773eb207ec619e78c0d1df41bfd9870"


def extract(dest, rev, *paths):
    data = sp.check_output(["git", "-C", REPO, "archive", rev, *paths])
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        archive.extractall(dest, filter="data")


def apply(dest, patch):
    sp.run(["git", "apply", "--check", patch], cwd=dest, check=True)
    sp.run(["git", "apply", patch], cwd=dest, check=True)


def main():
    inputs, work = map(lambda x: Path(x).resolve(), sys.argv[1:])
    work.mkdir()
    os.chdir(work)
    extract(".", AD, PRE + "ad-real-call-coverage")
    extract(".", AC, PRE + "ac-fixed-roots")
    ad = Path(PRE + "ad-real-call-coverage").resolve().rename(work / "ad")
    ac = Path(PRE + "ac-fixed-roots").resolve().rename(work / "ac_ref")
    sys.path.insert(0, str(ad))
    import run as source
    assert BASE == source.BASE and hashlib.sha256((ac/"fixed.patch").read_bytes()).hexdigest() == PATCH
    source.prepare(inputs, REPO)
    extract("base", BASE, "tests", "src", "eval", "visualize.py", "runtime_analyzer.py")
    shutil.copytree("base", "ac")
    apply("ac", ac / "fixed.patch")
    os.environ["JAVA_TOOL_OPTIONS"] = "-XX:ActiveProcessorCount=4 -Xmx5g"
    source.measure("parse", ["joern-cli/joern-parse", "--language", "JAVASRC", "src", "-o", "cpg.bin"])
    Path("services").mkdir()
    source.measure("export", ["joern-cli/joern-export", "--repr", "all", "--format", "dot",
                              "cpg.bin", "--out", "services/cli"])
    with open("oracle.tsv", "wb") as out:
        sp.run(["java", ad / "Oracle.java", "src"], stdout=out, check=True)
    print("Release ready", work, flush=True)


if __name__ == "__main__":
    main()
