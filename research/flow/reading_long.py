"""A list longer than one question: the model reads it twenty methods at a time, names five of every twenty, and then reads the named ones once more. The rules are in PROTOCOL.md.

reading_long.py ask INPUTS OUT.jsonl MODEL SHARD SHARDS LIST [FIRST.jsonl]     INPUTS of reading.py input with LIST_LENGTH; llama-server must listen on port 8080
                                                                                 FIRST: answers of reading_open.py for the first twenty methods, they are not asked again
reading_long.py report INPUTS ANSWERS FIRST.jsonl RANKS LIST                     the registered comparison
MASK, THINK: as in reading_open.py
"""

import csv
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE)]

import reading
from reading import SIZE


def cut(r, lists):
    """The same bug with shorter lists; methods that are in no list are forgotten, so the neutral names depend on the question only."""
    lists = {k: lists.get(k, []) for k in reading.LISTS}
    return {**r, "lists": lists, "methods": {i: v for i, v in r["methods"].items() if int(i) in set().union(*lists.values())}}


def parts(r, k):
    """The questions about every twenty methods. The first one is the question of reading_open.py, letter by letter."""
    whole = r["lists"][k]
    return [cut(r, {q: v[:SIZE] for q, v in r["lists"].items()})] + [cut(r, {k: whole[i:i + SIZE]}) for i in range(SIZE, len(whole), SIZE)]


def named(order, ids):
    return [order[i - 1] for i in dict.fromkeys(ids) if 1 <= i <= len(order)]


def final(r, k, answers):
    """The methods named in the parts, in the order of the list. An answer without numbers counts as the first five of its part."""
    chosen = {i for part, ids in zip(parts(r, k), answers) for i in named(part["lists"][k], ids or range(1, 6))}
    return cut(r, {k: [i for i in r["lists"][k] if i in chosen]})


def ask(inputs, out, model, shard, shards, k, first=None):
    import os
    import reading_open
    known = {a["case"]: a["ids"] for a in map(json.loads, open(first)) if a["list"] == k} if first else {}
    rows = [r for r in sorted(reading.rows_of(inputs), key=lambda r: r["case"]) if set(r["truth"]) & set(r["lists"][k])]
    library = reading.library_names() if os.environ.get("MASK") else None
    with Path(out).open("a") as h:
        def one(r, step):
            t0 = time.time()
            ids, text, d = reading_open.answer(r, k, library)
            row = {"case": r["case"], "list": k, "step": step, "ids": ids, "text": "" if ids else text[:300], "models": [model], "tokens": d["usage"]["prompt_tokens"], "written": d["usage"]["completion_tokens"],
                   "seconds": round(time.time() - t0, 1)}
            h.write(json.dumps(row) + "\n")
            h.flush()
            print(*(row[x] for x in ("case", "step", "tokens", "written", "seconds")), flush=True)
            return ids
        for r in rows[int(shard)::int(shards)]:
            answers = [known[r["case"]] if i == 0 and r["case"] in known else one(p, i + 1) for i, p in enumerate(parts(r, k))]
            if len(answers) > 1:
                one(final(r, k, answers), "final")


def report(inputs, answers, first, ranks, k):
    import last
    said = {(a["case"], a["step"]): a["ids"] for f in ([answers] if Path(answers).is_file() else sorted(Path(answers).rglob("*.jsonl"))) for a in map(json.loads, open(f))}
    known = {a["case"]: a["ids"] for a in map(json.loads, open(first)) if a["list"] == k}
    own = {r[0]: int(r[3]) or 10 ** 6 for r in csv.reader(next(Path(ranks).rglob(reading.LISTS[k] + ".csv")).open())}
    places = {"own": {}, "short": {}, "long": {}}
    kept, bad, held = set(), 0, 0
    for r in reading.rows_of(inputs):
        n, whole = r["case"], r["lists"][k]
        held += bool(set(r["truth"]) & set(whole))
        place = lambda order: 1 + min(order.index(t) for t in r["truth"] if t in order)
        places["own"][n] = own[n]
        ps = parts(r, k)
        begin = ps[0]["lists"][k]
        front = named(begin, known.get(n, []))
        places["short"][n] = place(front + [i for i in begin if i not in front]) if set(r["truth"]) & set(begin) else max(own[n], SIZE + 1)
        if not set(r["truth"]) & set(whole):
            places["long"][n] = max(own[n], len(whole) + 1)
            continue
        got = [known[n] if i == 0 and n in known else said[n, i + 1] for i in range(len(ps))]
        last_list = final(r, k, got)["lists"][k]
        if set(r["truth"]) & set(last_list):
            kept.add(n)
        best = named(last_list, said[n, "final"]) if len(ps) > 1 else front
        bad += len(best) < 5
        order = list(dict.fromkeys(best + last_list + whole))
        places["long"][n] = place(order)
    names = sorted(places["own"])
    print(f"{len(names)} bugs, list {k}, {held} with the cause in the long list, {bad} last answers with fewer than five numbers")
    for x, v in places.items():
        print(f"{x:6s} first 1, 3, 5, 10, 20:", *[sum(v[n] <= q for n in names) for q in (1, 3, 5, 10, 20)])
    for title, a, b in (("the long list read in parts against the first twenty read", "long", "short"), ("the long list read in parts against the own order", "long", "own")):
        for q in (5, 1, 3):
            print(f"{'PRIMARY ' if (b, q) == ('short', 5) else ''}{title}, first {q}:", last.compare(places, a, b, names, lambda p: p <= q))
    for lo in range(1, max(len(r["lists"][k]) for r in reading.rows_of(inputs)), SIZE):
        ns = [n for n in names if lo <= own[n] < lo + SIZE]
        five = {x: sum(places[x][n] <= 5 for n in ns) for x in ("short", "long")}
        print(f"cause at {lo}-{lo + SIZE - 1} of the own order: {len(ns)} bugs, named in a part {len(kept & set(ns))}, first 5 after the last question {five['long']}, first twenty read {five['short']}")
    return places


if __name__ == "__main__":
    {"ask": ask, "report": report}[sys.argv[1]](*sys.argv[2:])
