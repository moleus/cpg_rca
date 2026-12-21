"""Find source coordinates in recognized logs and exception headers outside stack syntax."""

import csv
import lzma
import re
from collections import defaultdict
from itertools import groupby
from pathlib import Path

import numpy as np

from whole.body_signal import observe
from whole.choice import HEADER, ROOT, labels_for, place, read, save, tsv, worst

SITE = re.compile(r"(?<![\w$.(])([\w$-]+\.java):(?:\[(\d+),\s*\d+\]|(\d+)(?=[:\s]|$))")


def locations(observation):
    logs, headers, _ = observation
    return {
        (m[1], int(m[2] or m[3]))
        for line in (*logs, *headers)
        for m in SITE.finditer(line)
        if int(m[2] or m[3]) > 0
    }


def assign(rows, sites):
    covers = defaultdict(list)
    names = {name for name, _ in sites}
    if sites:
        for i, row in enumerate(rows):
            if row[1].startswith("u"):
                continue
            path, label = row[2].rsplit(":", 1)
            name = path.rsplit("/", 1)[-1]
            if name in names:
                lo, hi = map(int, label.split(" ", 1)[0].split("-"))
                for item in sites:
                    if name == item[0] and lo <= item[1] <= hi:
                        covers[item].append(i)
    mask = np.zeros(len(rows), dtype=bool)
    for indices in covers.values():
        if len(indices) == 1:
            mask[indices[0]] = True
    unique = sum(len(v) == 1 for v in covers.values())
    return mask, unique, len(covers) - unique, len(sites) - len(covers)


def promote(prior, mask):
    return len(prior) * mask - worst(prior)


def run(wave, texts, out):
    folder = ROOT / wave
    refs = {r["issue"]: r for r in read(folder / "all-audit.csv")}
    assert refs.keys() == texts.keys()
    queries = dict(zip(texts, observe(texts.values()), strict=True))
    labels = defaultdict(set)
    for row in tsv(folder / "targets.tsv.gz"):
        labels[row["issue"]].add(row["method"])
    assert labels.keys() <= refs.keys()
    results = []
    with lzma.open(folder / "methods.tsv.xz", "rt", encoding="utf-8") as f:
        reader = csv.reader(f, delimiter="\t")
        assert next(reader) == HEADER
        for key, group in groupby(reader, lambda r: r[0]):
            ref = refs.pop(key)
            rows = list(group)
            assert all(len(r) == len(HEADER) for r in rows)
            assert len(rows) == len({r[1] for r in rows}) == int(ref["pool"])
            prior = np.array([float(r[4] or 0) for r in rows])
            assert np.isfinite(prior).all()
            sites = locations(queries.pop(key))
            mask, unique, ambiguous, absent = assign(rows, sites)
            lifted = promote(prior, mask) if unique else prior
            y = labels_for([r[2] for r in rows], labels[key])
            assert len(labels[key]) == int(ref["gold"]) and y.sum() == int(
                ref["mapped"]
            )
            assert place(prior, y) == int(ref["initialized"])
            results.append(
                {
                    "wave": wave,
                    "issue": key,
                    "repo": ref["repo"],
                    "primary": ref["primary"],
                    "pool": len(rows),
                    "sites": len(sites),
                    "unambiguous": unique,
                    "ambiguous": ambiguous,
                    "absent": absent,
                    "methods": int(mask.sum()),
                    "edited": int((y & mask).sum()),
                    "initialized": ref["initialized"],
                    "rank": place(lifted, y),
                }
            )
    assert not refs and not queries
    out.mkdir(parents=True, exist_ok=True)
    save(out / (wave + ".csv"), results)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    from .ninth import descriptions, wave

    run(wave, descriptions(), Path("whole/results/direct-location"))
