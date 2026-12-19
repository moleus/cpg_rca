"""Small offline audit of denominators, labels, ranks and paired outcomes."""

import csv
from collections import Counter
from pathlib import Path

from evaluate import exact


def read(path):
    with open(path) as f:
        return list(csv.DictReader(f))


def hit(row, field):
    return 0 < int(row[field]) <= 10


def audit():
    exported = read("cases.csv")
    assert len({r["issue"] for r in exported}) == len(exported)
    seen = set()
    for cohort, d in [("initial", Path(".")), ("replication", Path("validation"))]:
        issues = read(d / "issues.csv")
        keys = {x["issue"] for x in issues}
        assert len(keys) == len(issues) and not seen.intersection(keys)
        seen.update(keys)
        corpus = [r for r in exported if r["cohort"] == cohort]
        rows = [r for r in corpus if r["bm25"]]
        assert {x["issue"] for x in corpus} == {
            x["issue"] for x in read(d / "links.csv") if x["strict"] == "1"
        }
        assert {x["issue"] for x in rows} == {
            x["issue"] for x in corpus if int(x["log_lines"])
        }
        print(
            cohort, "reports", len(keys), "pairs", len(corpus), "with logs", len(rows)
        )
        counts = Counter(x["issue"] for x in read(d / "targets.csv"))
        assert all(counts[r["issue"]] == int(r["java_files"]) for r in corpus)
        query_keys = [
            s.split("\t")[0] for s in (d / "features.tsv").read_text().splitlines()
        ]
        assert query_keys == [x["issue"] for x in rows]
        for x in rows:
            assert 0 <= int(x["bm25"]) <= 30
            assert (x["bm25"] == "1") == (x["pairs"] == "1")
            assert (x["named_freq"] == "1") == (x["named_pairs"] == "1")
        methods = ["bm25", "both", "pairs", "named_same", "named_freq", "named_pairs"]
        print("subset n", *methods)
        for label, subset in [
            ("all", rows),
            ("single", [x for x in rows if x["java_files"] == "1"]),
            ("no_detected_frames", [x for x in rows if x["frames"] == "0"]),
            (
                "single_no_detected_frames",
                [x for x in rows if x["frames"] == "0" and x["java_files"] == "1"],
            ),
        ]:
            print(
                label, len(subset), *[sum(hit(x, k) for x in subset) for k in methods]
            )
        for a, b in [
            ("named_pairs", "named_freq"),
            ("named_pairs", "bm25"),
            ("both", "bm25"),
        ]:
            w = sum(hit(x, a) and not hit(x, b) for x in rows)
            l = sum(hit(x, b) and not hit(x, a) for x in rows)
            print(a, b, "wins", w, "losses", l, "p", exact(w, l))


if __name__ == "__main__":
    audit()
