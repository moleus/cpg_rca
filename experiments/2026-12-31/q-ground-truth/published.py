"""Recompute identifiable quantities from published summaries, keeping cohorts apart."""
import csv
import io
import json
from collections import Counter
from itertools import product

from evidence import require

BASE = "BM25"
ALT = "CF_anchor_cap"
K = 50


def rows_for(data, name):
    return list(csv.DictReader(io.StringIO(data[name].decode())))


def pair(row, all_hit):
    n = int(row["n_gold"])
    require(n > 0, "empty")
    answer = []
    for arm in (BASE, ALT):
        found = int(row[arm + "_targets"])
        first = int(row[arm + "_first"])
        require(0 <= found <= n and found + int(row[arm + "_false"]) == K, "budget")
        require(1 <= first <= K + 1 and (first <= K) == (found > 0), "first")
        answer.append(int(found == n if all_hit else found > 0))
    return tuple(answer)


def summarize(pairs):
    n = len(pairs)
    base, alt = map(sum, zip(*pairs))
    return {"n": n, "base": base, "alt": alt, "delta_pp": round(100*(alt-base)/n, 4),
            "wins": pairs.count((0, 1)), "losses": pairs.count((1, 0))}


def cohort(rows):
    require(len({r["case"] for r in rows}) == len(rows), "duplicate")
    return {"any": summarize([pair(r, False) for r in rows]),
            "all": summarize([pair(r, True) for r in rows]),
            "multi": sum(int(r["n_gold"]) > 1 for r in rows),
            "has_gap": sum(int(r["has_gap"]) for r in rows),
            "targets": sum(int(r["n_gold"]) for r in rows),
            "partial_cases": [r["case"] for r in rows if pair(r, False) != pair(r, True)]}


def scenarios(rows, mapping):
    keys = [mapping[c]["paired_key"] for c in ("Compress15", "Compress30")]
    require(sorted(keys) == sorted(r["case"] for r in rows if pair(r, False) == (0, 1)), "gains")
    # Each arm adds/drops two. Slots common, unique to either, and outside both exist.
    for r in rows:
        if r["case"] in keys:
            require(int(r[ALT + "_added"]) == 2 and int(r["n_methods"]) > K+2, r["case"])
    others = [pair(r, False) for r in rows if r["case"] not in keys]
    choices = {"neither": (0, 0), "both": (1, 1), "base": (1, 0), "alt": (0, 1)}
    outcomes = [{"Compress15": a, "Compress30": b, **summarize(others+[choices[a], choices[b]])}
                for a, b in product(choices, repeat=2)]
    return {"two_singletons": outcomes, "exclude_both": summarize(others),
            "exclude_only_C30": summarize(others + [(0, 1)]),
            "exclude_all_gap_cases": cohort([r for r in rows if r["has_gap"] == "0"])}


def check(data, mapping):
    a = json.loads(data["A-results.json"])["observations"]
    first = rows_for(data, "B-results_paired.csv")
    replication = rows_for(data, "B-results_replication_paired.csv")
    require(len(a) == 10 and len(first) == 41 and len(replication) == 13, "cohort drift")
    for case, record in mapping.items():
        if case.startswith("G"):
            row, = [r for r in a if r["id"] == int(case[1:])]
            size = row["targets"]
        else:
            row, = [r for r in first if r["case"] == record["paired_key"]]
            size = int(row["n_gold"])
            require(int(row["has_gap"]) == int(record["gap_only"] + record["both"] > 0), case)
        require(record["old_targets"] == size, case)
    f = [json.loads(s) for s in data["F-reference_outcomes.jsonl"].splitlines()]
    test = [r for r in f if r["split"] == "test"]
    return ({"A": {"n": len(a), "targets": sum(r["targets"] for r in a),
                   "multi": sum(r["targets"] > 1 for r in a),
                   "historical_test_status": dict(Counter(r["strict"] for r in a))},
             "B": {"k": K, "base": BASE, "alt": ALT,
                   "initial": cohort(first), "replication": cohort(replication)}},
            {"F_test": {"n": len(test), "status": dict(Counter(r["status"] for r in test)),
                        "multi": sum(len(r["targets"]) > 1 for r in test)}},
            scenarios(first, mapping))
