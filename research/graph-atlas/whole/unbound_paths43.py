"""Recover paths and coordinates of unbound tree IDs without exporting method bodies."""
import csv
import lzma
import re
import sys
from collections import defaultdict
from hashlib import sha256
from itertools import groupby
from pathlib import Path

from collect43 import ROOT, PANELS, index, read

KEY = re.compile(r"(.+):(\d+)-(\d+) (.+)")


def project(wave, methods):
    results = ROOT / "whole/results"
    panel = results / wave
    folder = results / "cuts43" / wave
    expected, = [r.split()[0] for r in (panel / "export.sha256").read_text().splitlines()
                 if r.endswith("/methods.tsv.xz")]
    h = sha256()
    with methods.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    assert h.hexdigest() == expected
    cases = index(read(panel / "body.csv"), "issue")
    graph = index(read(folder / "graphs.csv"), "issue")
    assert len(cases) == PANELS[wave] and graph.keys() == cases.keys()
    conflicts = defaultdict(set)
    for r in read(folder / "conflicts.csv"):
        conflicts[r["issue"]].add(r["path"])
    unbound = index(read(folder / "unbound.csv"), "issue", "id")
    direct = index(read(panel / "evaluation/edits.csv"), "issue", "id")
    with lzma.open(methods, "rt") as f:
        data = csv.reader(f, delimiter="\t")
        assert next(data)[:5] == ["issue", "id", "method", "production", "prior_score"]
        for k, part in groupby(data, lambda r: r[0]):
            b = cases.pop((k,))
            g = graph[k,]
            h = sha256()
            numeric = 0
            n = 0
            for n, r in enumerate(part, start=1):
                h.update(("\t".join(r[:3]) + "\n").encode())
                if not r[1].isdigit():
                    assert r[1].startswith("u")
                    continue
                numeric += 1
                assert int(r[1]) == n == numeric
                row = unbound.pop((k, r[1]), None)
                if row is None:
                    continue
                path, lo, hi, name = KEY.fullmatch(r[2]).groups()
                category = ("production" if int(r[3]) else "other") + (
                    "_conflict" if path in conflicts[k] else "_ordinary")
                assert category == row["group"] and row["role"] == r[15]
                yield dict(**row, path=path, start=lo, end=hi,
                           name_sha256=sha256(name.encode()).hexdigest(),
                           direct=int((k, r[1]) in direct))
            assert n == int(b["rows"]) and numeric == int(g["methods"])
            assert n - numeric == int(b["without_declaration"])
            assert h.hexdigest() == b["order"]
    assert not cases and not unbound


if __name__ == "__main__":
    assert __debug__ and len(sys.argv) == 3
    writer = csv.DictWriter(sys.stdout, fieldnames=("issue", "id", "group", "expressions", "role",
                                                     "path", "start", "end", "name_sha256", "direct"),
                            lineterminator="\n")
    writer.writeheader()
    writer.writerows(project(sys.argv[1], Path(sys.argv[2])))
