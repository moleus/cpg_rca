"""The upstream CLI catches service failures. Compare its JSON as well as status."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

root = Path.cwd()
bad = 'digraph { x -> ; }'
runs = []
with tempfile.TemporaryDirectory(dir=".") as scratch:
    for variant in ["base", "patched"]:
        wd = Path(scratch, variant)
        folder = wd/"input"/"broken"
        folder.mkdir(parents=True)
        (folder/"export.dot").write_text(bad)
        run = subprocess.run([sys.executable, "-B", root/variant/"builder.py", "--services-dir",
                              "input", "--output-dir", "result"], cwd=wd, capture_output=True)
        report = (wd/"result/services_index.json").read_bytes()
        record, = json.loads(report)
        assert record["status"] == "error" and record["error"].startswith("ValueError:")
        # Exclude clock time and traceback locations in the two different copies.
        log = re.sub(rb"(?m)^\d\d:\d\d:\d\d ", b"", run.stderr)
        log = re.sub(rb'File "[^"]*/builder\.py", line \d+', b"File builder.py", log)
        runs.append((run.returncode, report, run.stdout, log))
assert runs[0] == runs[1]
print(json.dumps(dict(equal=True, status=record["status"], process_exit=runs[0][0],
                      report_sha256=hashlib.sha256(report).hexdigest()), indent=2))
