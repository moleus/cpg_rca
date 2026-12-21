"""Diagnostic after scoring. Is a call-site ID needed to predict this rejection flag?"""

import csv
import lzma
from collections import Counter
from itertools import groupby

from fourteenth_tables import BASE, save


def stream(name):
    with lzma.open(BASE / (name + ".tsv.xz"), "rt") as f:
        reader = csv.reader(f, delimiter="\t")
        next(reader)
        yield from groupby(reader, lambda r: r[:2])


def main():
    report = []
    for (key, edges), (check, starts) in zip(
        stream("steps"), stream("starts"), strict=True
    ):
        assert key == check
        # Drop all edge IDs and site IDs. A return following any argument
        # in the same segment suffices for the purely structural flag.
        links = {(m, n): (parent, op) for _, _, m, n, parent, op, _, _ in edges}
        counts = [Counter(), Counter()]
        for _, _, _, mode, n, d, conflicts, missing, matched, *_ in starts:
            c = counts[int(mode)]
            c["witnesses"] += 1
            crossed = paired = unbroken = entered = ever = False
            for _ in range(int(d)):
                n, op = links[mode, n]
                if op in ("store", "load"):
                    entered = False
                    crossed = True
                elif op == "argument":
                    entered = ever = True
                elif op == "return":
                    paired |= entered
                    unbroken |= ever
            assert links[mode, n] == ("0", "null")
            rejected = bool(int(conflicts) or int(missing))
            c["rejected"] += rejected
            c["matches"] += int(matched)
            c["unavailable"] += int(missing)
            c["paired_in_segment"] += paired
            c["disagree"] += paired != rejected
            c["touch_field"] += crossed
            c["additional_without_reset"] += unbroken and not paired
        for mode, c in enumerate(counts):
            report.append(
                {
                    "issue": key[0],
                    "view": key[1],
                    "mode": mode,
                    **{
                        k: c[k]
                        for k in (
                            "witnesses",
                            "rejected",
                            "matches",
                            "unavailable",
                            "paired_in_segment",
                            "disagree",
                            "touch_field",
                            "additional_without_reset",
                        )
                    },
                }
            )
    with (BASE / "stock.csv").open() as f:
        expected = {
            (r["issue"], r["view"]): int(r["starts"]) for r in csv.DictReader(f)
        }
    actual = Counter()
    for r in report:
        actual[r["issue"], r["view"]] += r["witnesses"]
    assert len(expected) == 932 and all(actual[k] == v for k, v in expected.items())
    save("witness-structure", report)
    for v in ("prior", "all"):
        print(
            v,
            {
                k: sum(r[k] for r in report if r["view"] == v)
                for k in list(report[0])[3:]
            },
        )


if __name__ == "__main__":
    assert __debug__
    main()
