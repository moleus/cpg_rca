"""Location-independent helpers for working from a copy of rca-evidence."""

import csv, os, sys
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent
LAB = ROOT.parent
DEEP = LAB / "deep"
OLD = DEEP / "rpc"
TMP = Path(os.environ.get("RCA_QUALITY", "/tmp/quality"))
TMP.mkdir(exist_ok=True, parents=True)
sys.path.insert(0, str(OLD))
sys.path.insert(0, str(LAB / "ob"))


def read(path):
    with open(path) as f:
        return list(csv.DictReader(f))


def write(path, rows):
    rows = list(rows)
    with open(path, "w") as f:
        out = csv.DictWriter(f, rows[0].keys(), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def grouped(rows, field):
    result = {}
    for r in rows:
        result.setdefault(r[field], []).append(r)
    return result
