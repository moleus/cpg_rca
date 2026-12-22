"""Run python3 -Bm whole.enclosing_ids from graph-atlas. Emit CSV on stdout."""

import csv
import gzip
import lzma
import sys
from pathlib import Path

WAVES = "ninth tenth eleventh twelfth fourteenth nineteenth".split()
ISSUES = set("""
ZEPPELIN-286 ZEPPELIN-3818 ZEPPELIN-5897 BROOKLYN-278 BROOKLYN-313 HAMA-973
TWILL-120 WHIRR-363 DIRSERVER-1894 QPID-2349 PHOENIX-4289 DRILL-3714 PIG-1591
ARROW-17785 CAUSEWAY-1600 WAVE-333
""".split())


def join(folder):
    with gzip.open(folder / "targets.tsv.gz", "rt", encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream, delimiter="\t", quoting=csv.QUOTE_NONE)
        assert next(reader) == ["issue", "method"]
        targets = [(k, m) for k, m in reader if k in ISSUES]
    wanted = set(targets)
    ids = {}
    with lzma.open(folder / "methods.tsv.xz", "rt", encoding="utf-8") as stream:
        assert next(stream).split("\t")[:3] == ["issue", "id", "method"]
        for line in stream:
            k, i, m, _ = line.split("\t", 3)
            if (k, m) in wanted:
                assert (k, m) not in ids and i.isdigit(), (k, m, i)
                ids[k, m] = i
    assert ids.keys() == wanted, wanted - ids.keys()
    return [(folder.name, k, ids[k, m], m) for k, m in targets]


if __name__ == "__main__":
    assert __debug__
    rows = [r for w in WAVES for r in join(Path("whole/results") / w)]
    assert {k for _, k, _, _ in rows} == ISSUES
    assert len({(w, k) for w, k, _, _ in rows}) == len(ISSUES)
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["wave", "issue", "id", "method"])
    out.writerows(rows)
