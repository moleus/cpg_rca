"""The sum of the place in the own order of a list and the place after the reading. The rule is in PROTOCOL.md, it has no parameters.

reading_sum.py apache INPUTS ANSWERS.jsonl RANKS.csv LABELS
reading_sum.py defects4j INPUTS ANSWERS.jsonl RANKS
"""

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "scale")]

import last
import reading
import reading_apache


def added(order, ids):
    """The list again: by the sum of both places, equal sums by the place after the reading."""
    named = [order[i - 1] for i in dict.fromkeys(ids) if 1 <= i <= len(order)]
    after = {m: j for j, m in enumerate(named + [m for m in order if m not in named])}
    return sorted(order, key=lambda m: (order.index(m) + after[m], after[m]))


def with_sums(places, rows, answers):
    said = {(a["case"], a["list"]): a["ids"] for a in map(json.loads, open(answers))}
    for k in reading.LISTS:
        for name, own in list(places[k].items()):
            order = rows[name]["lists"][k] if name in rows else []
            true = set(rows[name]["truth"]) & set(order) if name in rows else set()
            mine = added(order, said[name, k]) if true else []
            places["sum " + k][name] = 1 + min(map(mine.index, true)) if true else max(own, reading.SIZE + 1)
    return places


def table(places, names):
    for k, v in places.items():
        print(f"{k:11s} first 1, 3, 5, 10, 20:", *[sum(v[n] <= q for n in names) for q in (1, 3, 5, 10, 20)])


def apache(inputs, answers, ranks, labels):
    import recount_eval
    info, places, _ = reading_apache.placed(inputs, answers, ranks, labels, reading_apache.SINCE)
    with_sums(places, {r["case"]: r for r in reading.rows_of(inputs)}, answers)
    names, project = sorted(info), {k: r["project"] for k, r in info.items()}
    table(places, names)
    for title, a, b in (("F1. PRIMARY the sum against the own order, list of the graph", "sum graph", "graph"), ("F2. the sum, the list of the graph against the list without it", "sum graph", "sum text"),
                        ("the sum against the reading alone, list of the graph", "sum graph", "read graph"), ("the sum against the own order, list without the graph", "sum text", "text")):
        for q in (5, 1, 3):
            print(recount_eval.line(f"{title}, first {q}", recount_eval.compare(places, a, b, names, project, q), len(names)))


def defects4j(inputs, answers, ranks):
    rows = {r["case"]: r for r in reading.rows_of(inputs)}
    said = {(a["case"], a["list"]): a["ids"] for a in map(json.loads, open(answers))}
    places = defaultdict(dict)
    for k, v in reading.LISTS.items():
        first = {r[0]: int(r[3]) or 10 ** 6 for r in csv.reader(next(Path(ranks).rglob(v + ".csv")).open())}
        for name, r in rows.items():
            order, true = r["lists"][k], set(r["truth"]) & set(r["lists"][k])
            places[k][name] = first[name]
            named = [order[i - 1] for i in dict.fromkeys(said[name, k]) if 1 <= i <= len(order)] if true else []
            after = named + [m for m in order if m not in named]
            places["read " + k][name] = 1 + min(map(after.index, true)) if true else max(first[name], reading.SIZE + 1)
    with_sums(places, rows, answers)
    table(places, sorted(rows))
    for a, b in (("sum graph", "graph"), ("sum graph", "sum text"), ("sum graph", "read graph")):
        for q in (5, 1, 3):
            print(f"{a} against {b}, first {q}:", last.compare(places, a, b, sorted(rows), lambda p: p <= q))


if __name__ == "__main__":
    {"apache": apache, "defects4j": defects4j}[sys.argv[1]](*sys.argv[2:])
