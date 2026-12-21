"""Post-ranking audit of changes in the best edited method and its competitors."""

import csv
import lzma
from collections import Counter, defaultdict
from itertools import groupby

from alternative_verify import BASE, ROOT, WAVES, read, scores, signals


def save(name, rows):
    with (ROOT / name).open("w") as f:
        w = csv.DictWriter(f, rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def reason(paths, model):
    d, bits = paths.get(2, (-1, 0))
    if bits & 1 and (model == "walk" or d <= 24):
        return ("supplied" if bits & 2 else "stored"), d
    return "receiver", paths[3][0]


def main():
    transitions = defaultdict(list)
    for r in read(ROOT / "transitions.csv"):
        if r["new"] in ("walk24", "walk"):
            transitions[r["issue"]].append(r)
    digits = {
        (r["issue"], r["model"]): r["best_id"] for r in read(ROOT / "thresholds.csv")
    }
    edits = defaultdict(set)
    for r in read(ROOT / "top-and-edits.tsv.gz"):
        if r["edit"] == "1":
            edits[r["issue"]].add(r["id"])
    ledgers = {k: v for k, v in signals() if k in transitions}
    out = []
    examples = []
    for w in WAVES:
        active = {k for k, items in transitions.items() if items[0]["wave"] == w}
        if not active:
            continue
        with lzma.open(BASE / w / "methods.tsv.xz", "rb") as f:
            names = f.readline().decode().strip().split("\t")
            for k, group in groupby(f, lambda b: b.split(b"\t", 1)[0].decode()):
                if k not in active:
                    continue
                batch = [
                    dict(zip(names, x.decode().rstrip("\n").split("\t"), strict=True))
                    for x in group
                ]
                paths = ledgers[k]
                values = {
                    r["id"]: scores(r, paths.get(r["id"], {}), False, False)
                    for r in batch
                }
                for change in transitions[k]:
                    old, new = change["old"], change["new"]
                    x, y = float(change["old_best"]), float(change["new_best"])
                    i = digits[k, new]
                    assert i in edits[k] and values[i][new] == y
                    best = next(r for r in batch if r["id"] == i)
                    before = {i for i, t in values.items() if t[old] >= x}
                    after = {i for i, t in values.items() if t[new] >= y}
                    assert len(before) == int(change["old_rank"]) and len(after) == int(
                        change["new_rank"]
                    )
                    promoted = after - before - edits[k]
                    demoted = before - after - edits[k]
                    kinds = Counter()
                    for row in batch:
                        j = row["id"]
                        if j not in promoted:
                            continue
                        a, b = values[j][old], values[j][new]
                        assert b > a
                        why, d = reason(paths[j], new)
                        kinds[why] += 1
                        examples.append(
                            {
                                "issue": k,
                                "old": old,
                                "new": new,
                                "id": j,
                                "method": row["method"],
                                "before": a,
                                "after": b,
                                "threshold": y,
                                "kind": why,
                                "edges": d,
                                "repeat": int(
                                    bool(paths[j][3 if why == "receiver" else 2][1] & 8)
                                ),
                            }
                        )
                    route = paths.get(i, {})
                    out.append(
                        {
                            "issue": k,
                            "old": old,
                            "new": new,
                            "delta": change["delta"],
                            "best": best["method"],
                            "before": len(before),
                            "after": len(after),
                            "best_before": x,
                            "best_after": y,
                            "ordinary_value": route.get(0, (-1,))[0],
                            "compatible_value": route.get(2, (-1,))[0],
                            "ordinary_receiver": route.get(1, (-1,))[0],
                            "compatible_receiver": route.get(3, (-1,))[0],
                            "new_competitors": len(promoted),
                            "removed_competitors": len(demoted),
                            "supplied": kinds["supplied"],
                            "stored": kinds["stored"],
                            "receiver": kinds["receiver"],
                        }
                    )
    assert len(out) == sum(map(len, transitions.values()))
    save("competition.csv", out)
    save("competitors.csv", examples)
    print(
        "verified changed outcomes", len(out), "competitor occurrences", len(examples)
    )


if __name__ == "__main__":
    main()
