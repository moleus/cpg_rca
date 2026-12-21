"""Exploratory paired stress test. Vary only the evidence available to exact-site search."""

import csv
import os
import sys
from collections import Counter, defaultdict

from . import alternative_run as ar
from .alternative_primary import WAVES, primary, run
from .alternative_sites import classify, read

sides = ("prefix", "suffix")


def kept_records(mode):
    assert mode in sides
    counts = defaultdict(Counter)
    all_rows = defaultdict(Counter)
    with (ar.out / "order-intakes.tsv").open() as f:
        for x in csv.DictReader(f, delimiter="\t"):
            k = x["issue"]
            t = (x["stem"], x["caller"], int(x["line"]), x["callee"])
            all_rows[k][t] += 1
            j = int(x["ordinal"])
            needed = j if mode == "prefix" else int(x["frames"]) - j + 2
            assert needed >= 2
            if needed <= 5:
                counts[k][t] += 1
    old = ar.pairs(False)
    assert set(old) == set(all_rows)
    kept = defaultdict(list)
    for k, entries in old.items():
        assert all_rows[k] == {tuple(z[:4]): z[4] for z in entries}
        for z in entries:
            c = counts[k][tuple(z[:4])]
            if c:
                kept[k].append(z[:4] + [c])
    return kept


def classify_change(k, data, full, kept):
    _, before = classify(k, full[k], data, True)
    _, after = classify(k, kept[k], data, False)
    assert after <= before
    return before, after


def output(mode):
    return ar.out / ("five-" + mode)


def replay(wave, mode, lane, lanes, heap):
    assert 0 <= lane < lanes and wave in WAVES
    kept, full = kept_records(mode), ar.pairs(False)
    changed = []
    for k in primary(wave):
        data = read(ar.out / wave, k)
        before, after = classify_change(k, data, full, kept)
        if after and after != before:
            changed.append((data["stats"]["nodes"], k))
    # Assign all partially retained cases. Reuse empty and identical sets at ranking.
    keys = [k for _, k in sorted(changed, reverse=True)[lane::lanes]]
    if keys:
        run(wave, heap, keys, kept=kept, output=output(mode))


if __name__ == "__main__":
    replay(os.environ["ATLAS_INTAKE"], sys.argv[2], *map(int, sys.argv[3:]))
