"""Inspect the tie blocks for added, edited methods with positive bonuses."""

import csv
import lzma
from collections import Counter, defaultdict

from fourteenth_tables import BASE, save, table


def main():
    wanted = defaultdict(set)
    for r in table(BASE / "primary-edits.csv"):
        if r["in_prior"] == "0" and r["checked_kind"] != "none":
            wanted[r["issue"]].add(r["id"])
    total = Counter()
    counts = defaultdict(Counter)
    labels = []
    # Read initialized candidates directly and substitute every nonzero
    # increment, including those outside the first ten.
    with lzma.open(BASE / "methods.tsv.xz", "rt") as f:
        reader = csv.reader(f, delimiter="\t")
        next(reader)
        for row in reader:
            k = row[0]
            if k in wanted:
                counts[k][float(row[4] or 0)] += 1
                total[k] += 1
    above_initial = {k: d.copy() for k, d in counts.items()}
    with lzma.open(BASE / "decisions.tsv.xz", "rt") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            k = r["issue"]
            if k not in wanted or r["view"] != "all":
                continue
            base = float(r["initialized"])
            score = float(r["checked_score"])
            counts[k][base] -= 1
            counts[k][score] += 1
            if r["id"] in wanted[k]:
                assert int(r["edit"]) and base == 0 and score > 0
                labels.append(r)
    result = []
    assert len(labels) == sum(map(len, wanted.values()))
    for r in labels:
        k = r["issue"]
        score = float(r["checked_score"])
        assert min(counts[k].values()) >= 0 and sum(counts[k].values()) == total[k]
        strict = sum(n for x, n in counts[k].items() if x > score)
        tied = counts[k][score]
        assert strict + tied == int(r["checked_rank"])
        result.append(
            {
                "issue": k,
                "id": r["id"],
                "kind": r["checked_kind"],
                "score": r["checked_score"],
                "prior_strictly_higher": sum(
                    n for x, n in above_initial[k].items() if x > score
                ),
                "strictly_higher": strict,
                "ties_including_self": tied,
                "optimistic": strict + 1,
                "worst": strict + tied,
            }
        )
    save("restored-ties", result)


if __name__ == "__main__":
    assert __debug__
    main()
