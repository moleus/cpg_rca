"""Secondary paired evidence cuts. The registered predictions are never rewritten."""

import csv
import gzip
import os
import sys
from pathlib import Path

from .ninth import dest, expected, wave, write_csv
from .ninth_graph import Worker
from .report import by_key
from .sixteenth_excerpt import VIEWS
from .sixteenth_loss import PATHS, index, ledger, summarize
from .sixteenth_stress import digest, project

BASE = Path("whole/results/seventeenth")
ENDPOINTS = ("any_root", *PATHS, "call_zero", "call_inclusive", "hit")


def build(scratch):
    assert os.getenv("WHOLE_PLACEBO") != "1"
    pins = list(by_key(wave + "-census").values())
    assert len(pins) == expected
    worker = Worker(heap=3072, cpus=1, extra=True, log_info=True)
    try:
        for pin in pins:
            project(worker, pin, scratch)
    finally:
        worker.close()


def calls(path, stream, targets):
    """Report a target at the starting method separately from a positive call path."""
    assert digest(path.read_bytes()) == stream
    found = {}
    with gzip.open(path, "rt") as f:
        for line in f:
            if not line.startswith("R\t"):
                continue
            row = line.split("\t")
            key = row[2]
            if key in targets:
                assert key not in found
                role, distance = int(row[9]), int(row[24])
                assert not (role and distance > 0)
                found[key] = 0 if role else distance
    return found


def augmented(scratch):
    flags = index("eligibility.csv", BASE, expected)
    audit = index("all-audit.csv", BASE, expected)
    for r in ledger(scratch, BASE, expected):
        key, view = r["issue"], r["projection"]
        if r["view"] == "all":
            cache = {}
            with gzip.open(dest / "prior" / (key + "-targets.tsv.gz"), "rt") as f:
                targets = {v["method"] for v in csv.DictReader(f, delimiter="\t")}
            assert len(targets) == int(flags[key]["gold"])
        if view not in cache:
            folder = dest / "graphs-all" if view == "all" else scratch / view
            found = calls(folder / (key + ".all.tsv.gz"), r["stream"], targets)
            assert len(found) == int(audit[key]["declared_targets"])
            cache[view] = found
        now, base = cache[view], cache["all"]
        assert base.keys() == now.keys()
        positive = {k for k in now if now[k] > 0}
        assert len(positive) == r["bothcall_targets"]
        zero = sum(v == 0 for v in now.values())
        yield dict(**r, call_zero=zero, call_inclusive=zero + len(positive),
                   from_zero=sum(base[k] == 0 for k in positive),
                   from_absent=sum(base[k] < 0 for k in positive))


def measure(scratch, out):
    rows = list(augmented(scratch))
    assert len(rows) == expected * (1 + len(VIEWS))
    projects = sorted({r["repo"] for r in rows})
    assert len(projects) == 4
    stats = list(summarize(rows, projects, ENDPOINTS))
    assert len(stats) == (1 + len(projects)) * len(VIEWS) * len(ENDPOINTS)
    out.mkdir(exist_ok=True, parents=True)
    write_csv(out / "cases.csv", rows)
    write_csv(out / "paired.csv", stats)


if __name__ == "__main__":
    assert __debug__ and wave == "seventeenth" and expected == 81
    scratch = Path(sys.argv[3]).resolve()
    assert not scratch.is_relative_to(dest)
    if sys.argv[2] == "build":
        build(scratch)
    elif sys.argv[2] == "measure":
        measure(scratch, Path(sys.argv[4]))
    else:
        raise ValueError("use WORK build SCRATCH or WORK measure SCRATCH OUTPUT")
