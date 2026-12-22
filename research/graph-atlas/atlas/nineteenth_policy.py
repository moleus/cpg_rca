"""Apply the locked traversal scores to complete anonymized method tables."""

import csv
from pathlib import Path

import numpy as np

from whole.choice import HEADER
from whole.path_mass import CHANNELS, PRIMARY, rank

PRIMARY_MODEL = "mass_" + PRIMARY


def groups():
    manifest = Path("results/next-projects.csv")
    with manifest.open() as f:
        rows = list(csv.DictReader(f))
    families = {r["prefix"]: r["scope"] for r in rows}
    if len(families) != 32 or len(rows) != len(families):
        raise ValueError("project registry")
    return families


def apply(rows, baseline, credits):
    if any(len(r) != len(HEADER) or r[0] or r[3] not in ("0", "1") for r in rows):
        raise ValueError("expected anonymized method rows")
    role = HEADER.index("all_role")
    ids = {int(r[1]) for r in rows if r[1].isdigit()}
    if not ids or ids != set(range(1, len(ids) + 1)) or len({r[1] for r in rows}) != len(rows):
        raise ValueError("method inventory")
    if set(credits) != set(CHANNELS):
        raise ValueError("missing channel")
    for r in rows:
        number = r[1]
        unmatched = number.startswith("u") and number[1:].isdigit() and number[1] != "0"
        if not unmatched and (not number.isdigit() or number[0] == "0"):
            raise ValueError("invalid candidate")
        if r[role] not in ("0", "1", "2", "3"):
            raise ValueError("role")
    eligible = np.array([r[1].isdigit() and r[3] == "1" and r[role] == "0" for r in rows])
    arrays = {}
    for key, records in credits.items():
        if not ids.issuperset(records) or any(type(q) is not int or q <= 0 for q in records.values()):
            raise ValueError("unknown or invalid credit")
        arrays[key] = [records.get(int(r[1]), 0) if r[1].isdigit() else 0 for r in rows]
    return {"mass_" + key: score for key, score in rank(baseline, eligible, arrays).items()}
