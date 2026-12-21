"""Measure frame-prefix and frame-suffix losses on the published pair inventory."""

import csv
import gzip
import sys
from collections import Counter, defaultdict
from pathlib import Path

from alternative_competition import save
from alternative_verify import ROOT, read
from fourteenth_tables import sign


def ordered(inputs):
    rows = []
    for path in inputs:
        with Path(path).open() as f:
            rows.extend(csv.DictReader(f, delimiter="\t"))
    rows.sort(key=lambda r: (r["issue"], int(r["ordinal"])))
    return (
        "\t".join(rows[0]) + "\n" + "".join("\t".join(r.values()) + "\n" for r in rows)
    ).encode()


def key(r):
    return tuple(r[x] for x in ("issue", "stem", "caller", "line", "callee"))


def audit(rows):
    pairs = read(ROOT / "pairs.tsv.gz")
    counts = {key(r): int(r["count"]) for r in pairs}
    assert len(counts) == len(pairs) and counts == Counter(map(key, rows))
    exact = {key(r) for r in pairs if int(r["exact"])}
    per_report = defaultdict(list)
    for r in rows:
        per_report[r["issue"]].append(r)
    result = []
    for p in read(ROOT / "positions.csv"):
        k = p["issue"]
        seq = per_report.pop(k, [])
        assert len(seq) == int(p["occurrences"])
        assert len({int(r["ordinal"]) for r in seq}) == len(seq)
        if seq:
            (size,) = {int(r["frames"]) for r in seq}
            assert all(2 <= int(r["ordinal"]) <= size for r in seq)
        matches = [int(r["ordinal"]) for r in seq if key(r) in exact]
        assert len(matches) == int(p["exact_occurrences"])
        result.append(
            {
                **{
                    x: p[x]
                    for x in (
                        "wave",
                        "repo",
                        "issue",
                        "primary",
                        "occurrences",
                        "exact_occurrences",
                    )
                },
                "frames_if_paired": size if seq else "",
                "prefix_needed": min(matches) if matches else "",
                # The caller is frame i. The preceding callee must also survive.
                "suffix_needed": size - max(matches) + 2 if matches else "",
            }
        )
    assert len(result) == 1714 and not per_report
    return result


def summarize(records):
    groups = defaultdict(list)
    for r in records:
        w = r["wave"]
        groups["original" if w == "original" else "six-intakes"].append(r)
        if r["primary"] == "1":
            g = w if w in ("original", "fourteenth") else "historical"
            groups[g + ".primary"].append(r)
    for group, rows in groups.items():
        seen = [r for r in rows if r["prefix_needed"]]
        for cap in (1, 2, 5, 10, 20, 50):
            head = {r["issue"] for r in seen if r["prefix_needed"] <= cap}
            tail = {r["issue"] for r in seen if r["suffix_needed"] <= cap}
            diffs = Counter()
            for r in seen:
                k = r["issue"]
                diffs[r["repo"]] += int(k in head) - int(k in tail)
            yield {
                "group": group,
                "reports": len(rows),
                "with_pairs": sum(int(r["occurrences"]) > 0 for r in rows),
                "exact_full": len(seen),
                "frames_kept": cap,
                "prefix": len(head),
                "suffix": len(tail),
                "both": len(head & tail),
                "prefix_only": len(head - tail),
                "suffix_only": len(tail - head),
                "loss_prefix": len(seen) - len(head),
                "loss_suffix": len(seen) - len(tail),
                "projects_with_net_change": sum(bool(x) for x in diffs.values()),
                "p_project": sign(diffs),
            }


def main():
    archive = ROOT / "pair-order.tsv.gz"
    if sys.argv[1:]:
        assert len(sys.argv) == 3
        txt = ordered(sys.argv[1:])
        cases = audit(list(csv.DictReader(txt.decode().splitlines(), delimiter="\t")))
        archive.write_bytes(gzip.compress(txt, mtime=0))
        save("retention-cases.csv", cases)
        save("retention-groups.csv", list(summarize(cases)))
    cases = audit(read(archive))
    for name, result in (("cases", cases), ("groups", summarize(cases))):
        assert read(ROOT / ("retention-" + name + ".csv")) == [
            {k: str(v) for k, v in r.items()} for r in result
        ]
    print("verified frame order, tuple multiplicities and retention", len(cases))


if __name__ == "__main__":
    main()
