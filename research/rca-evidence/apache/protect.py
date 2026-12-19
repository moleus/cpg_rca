"""Exploratory follow-up. Freeze leading candidates and change only the tail."""

import csv
import math
import random
from collections import defaultdict

from build import write
from evaluate import exact, is_hit, load, stats


def rank(items, kind, promote):
    order = [(int(promote and x["named"]), -x["base"]) for x in items]
    positions = [sum(b >= a for b in order) for a in order]
    scores = [
        (r <= 5, -r if r <= 5 else (1 + 0.25 * math.log2(1 + x[kind])) / (10 + r))
        for x, r in zip(items, positions)
    ]
    return min(
        (sum(t >= s for t in scores) for x, s in zip(items, scores) if x["hit"]),
        default=0,
    )


def main():
    data = defaultdict(list)
    for r in csv.DictReader(open("history_features.csv")):
        data[r.pop("issue")].append({k: int(v) for k, v in r.items()})
    annotations = {key: r for key, _, r in load()}
    rows = []
    for row in csv.DictReader(open("results.csv")):
        key = row["issue"]
        items = data[key]
        for x in items:
            x["named"] = annotations[key][x["index"]][0]
            x["zero"] = 0
        assert rank(items, "zero", False) == int(row["bm25"])
        out = {k: row[k] for k in ("issue", "repo", "candidates", "explicit", "bm25")}
        for mode, field in [("same", "zero"), ("freq", "past"), ("pairs", "together")]:
            out[mode] = rank(items, field, False)
            out["named_" + mode] = rank(items, field, True)
        rows.append(out)
    write("protected.csv", rows)
    stats(rows, ["bm25", "freq", "pairs", "named_same", "named_freq", "named_pairs"])
    for a, b in [
        ("pairs", "freq"),
        ("named_pairs", "named_same"),
        ("named_pairs", "named_freq"),
    ]:
        w = sum(is_hit(x, a) and not is_hit(x, b) for x in rows)
        l = sum(is_hit(x, b) and not is_hit(x, a) for x in rows)
        print(a, b, w, l, exact(w, l))
    # Shuffle counts only within positions 6..30 of the same ticket.
    rng = random.Random(437)
    totals = [0] * 199
    for row in rows:
        items = data[row["issue"]]
        if not any(x["hit"] and x["base"] <= 5 for x in items) and any(
            x["hit"] for x in items
        ):
            tail = [x for x in items if x["base"] > 5]
            counts = [x["together"] for x in tail]
            for i in range(len(totals)):
                rng.shuffle(counts)
                scores = [
                    (1 + 0.25 * math.log2(1 + c)) / (10 + x["base"])
                    for x, c in zip(tail, counts)
                ]
                totals[i] += any(
                    x["hit"]
                    and sum(t >= s for t in scores) <= 10 - (len(items) - len(tail))
                    for x, s in zip(tail, scores)
                )
        elif any(x["hit"] and x["base"] <= 5 for x in items):
            totals = [n + 1 for n in totals]
    print(
        "199 shuffled pairs Top10 min/mean/max",
        min(totals),
        sum(totals) / len(totals),
        max(totals),
    )


if __name__ == "__main__":
    main()
