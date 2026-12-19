from pathlib import Path
import csv, os, sys, gzip

AD = Path(__file__).resolve().parent
LAB = AD.parent
HARD = LAB / "hard"
sys.path.insert(0, str(HARD))
sys.path.insert(0, str(LAB.parents[1]))
from common_h import (  # noqa: F401 - shared imports for laboratory scripts
    read as old,
    indexed,
    by,
    tree,
    dbroot,
    table,
    jsondata,
    batches,
    root,
    TEMP,
)

CACHE = Path(os.environ.get("ADVISOR_CACHE", "/tmp/advisor"))
CACHE.mkdir(exist_ok=True, parents=True)


def read(name):
    path = AD / name
    with gzip.open(path, "rt") if str(path).endswith(".gz") else path.open() as f:
        return list(csv.DictReader(f))


def write(name, rows):
    rows = iter(rows)
    row = next(rows)
    with (AD / name).open("w") as f:
        w = csv.DictWriter(f, row.keys(), lineterminator="\n")
        w.writeheader()
        w.writerow(row)
        w.writerows(rows)


def registry():
    return indexed(old("catalogue.csv.gz"))


def cases():
    return {k: r for k, r in registry().items() if r["section"] == "scored"}
