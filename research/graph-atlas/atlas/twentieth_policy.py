"""One prospective distant order, with all candidates retained and worst ties."""

import csv
from pathlib import Path

import numpy as np

from whole.choice import HEADER
from whole.path_mass import worst

PRIMARY_MODEL = "distant"


def groups():
    with Path("results/reserve20.csv").open() as f:
        rows = list(csv.DictReader(f))
    families = {r["prefix"]: r["scope"] for r in rows}
    if len(families) != 43 or len(rows) != len(families) or list(families.values()).count("separate") != 31:
        raise ValueError("project registry")
    return families


def apply(rows, baseline, distance):
    scores = np.asarray(baseline)
    d = np.asarray(distance)
    n = len(rows)
    if n == 0 or scores.shape != (n,) or not np.isfinite(scores).all():
        raise ValueError("incomplete scores")
    if d.ndim != 2 or d.shape[0] != 2 or not 0 < d.shape[1] <= n or d.dtype.kind != "i":
        raise ValueError("graph dimensions")
    if np.any((d < -1) | (d == 0)):
        raise ValueError("graph distance")
    direct = d.shape[1]
    role, receiver = (HEADER.index("all_" + field) for field in ("role", "deep_receiver"))
    eligible = np.zeros(n, dtype=bool)
    ids = set()
    for i, row in enumerate(rows):
        if len(row) != len(HEADER) or row[0] or row[3] not in ("0", "1") or row[role] not in ("0", "1", "2", "3"):
            raise ValueError("expected anonymized table")
        key = row[1]
        if key in ids:
            raise ValueError("repeated ID")
        ids.add(key)
        if i >= direct:
            if not key.startswith("u") or not key[1:].isdigit() or key[1] == "0":
                raise ValueError("unexpected extra row")
            continue
        if key != str(i + 1) or int(row[receiver]) != d[1, i]:
            raise ValueError("graph alignment")
        eligible[i] = row[3] == "1" and row[role] == "0" and (d[0, i] < 0 or d[0, i] >= 3)
    return {PRIMARY_MODEL: n * eligible.astype(np.int64) - worst(scores)}
