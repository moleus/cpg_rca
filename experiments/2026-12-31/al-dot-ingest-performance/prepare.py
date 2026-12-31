"""Re-use AD's verified archives, importer extraction and JVM settings."""
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import io

AD = "9a836ee63c1b1b822f5ffe0fe64665d1b8534f28"
BASE = "f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8"
SUBDIR = "experiments/2026-12-31/ad-real-call-coverage"
repo = Path(__file__).resolve().parents[3]
inputs, work = map(lambda p: Path(p).resolve(), sys.argv[1:])
assert not sys.flags.optimize and sys.version_info[:3] == (3, 12, 14)
assert subprocess.check_output(["git", "-C", repo, "rev-parse", AD+"^"], text=True).strip() == BASE
work.mkdir()
os.chdir(work)
archive = subprocess.check_output(["git", "-C", repo, "archive", AD, SUBDIR])
with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
    tar.extractall(filter="data")
subprocess.run(["sha256sum", "-c", "SHA256SUMS"], cwd=SUBDIR, check=True)
sys.path.insert(0, str(work / SUBDIR))
from run import prepare, measure
prepare(inputs, repo)
os.environ["JAVA_TOOL_OPTIONS"] = "-XX:ActiveProcessorCount=4 -Xmx5g"
measure("parse", ["joern-cli/joern-parse", "--language", "JAVASRC", "src", "-o", "cpg.bin"])
measure("export", ["joern-cli/joern-export", "--repr", "all", "--format", "dot", "cpg.bin", "--out", "dot"])
