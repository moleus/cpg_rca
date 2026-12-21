"""Publish deterministic derivatives only after verifying the Git score checkpoint."""
import hashlib
import subprocess
from pathlib import Path

from whole import choice

OUT = Path("whole/results/line-transfer")


def check_seal(commit):
    assert __debug__ and len(commit)==40 and all(c in "0123456789abcdef" for c in commit)
    subprocess.run(["git","merge-base","--is-ancestor",commit,"HEAD"],check=True)
    for name in ("marks.csv","audit.csv","receipts.csv","sources.csv","inputs.sha256","rules.sha256"):
        path = OUT/name
        saved = subprocess.check_output(["git","show",commit+":research/graph-atlas/"+str(path)])
        assert saved == path.read_bytes()
    for name in ("inputs","rules"):
        subprocess.run(["sha256sum","--quiet","-c",OUT/(name+".sha256")],check=True)


def save(name,rows):
    path = OUT/(name+".csv")
    if not path.exists():
        choice.save(path,rows)
    assert choice.read(path) == [{k:str(v) for k,v in row.items()} for row in rows],name
    print(name,len(rows),hashlib.sha256(path.read_bytes()).hexdigest()[:12])
