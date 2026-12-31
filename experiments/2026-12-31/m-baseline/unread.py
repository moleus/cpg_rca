"""Post-hoc control for the authored fixtures only. Uses the full evidence view."""

import json
from hashlib import sha256

from rank import K, bm25, documents, evidence
from replay import HERE, prepare


def lists(flow, report):
    docs = documents([flow])
    query, frames = evidence(report)
    # Every explicit logger in these fixtures is on the application stack when it logs.
    seen = set(frames) & docs.keys()
    eligible = docs.keys() - seen
    scores = bm25(docs, query, True)
    ordered = sorted(eligible, key=lambda x: (-scores[x], sha256(x.encode()).digest()))
    calls = {y for x in seen for y in docs[x][2]} & eligible
    owners = {x.rsplit(".", 1)[0] for x in seen}
    siblings = {x for x in eligible if x.rsplit(".", 1)[0] in owners}

    def top(promoted):
        key = lambda x: (x not in promoted, -scores[x])
        names = sorted(ordered, key=key)
        boundary = key(names[K - 1])
        certain = {x for x in names if key(x) < boundary}
        possible = {x for x in names if key(x) <= boundary}
        if len(possible) == K:
            certain = possible
        return names[:K], certain, possible

    ranked = {"field": top(set()), "calls": top(calls), "owner": top(siblings)}
    return seen, calls == siblings, ranked


def run():
    cases, oracle = prepare()
    predictions = [lists(*case) for case in cases]
    reference = json.loads((HERE / "results.json").read_text(encoding="utf-8"))["full"]["cases"]
    rows = []
    for (seen, equal, ranks), ref, (op, kind, _) in zip(predictions, reference, oracle, strict=True):
        assert (ref["operation"], ref["kind"]) == (op, kind)
        target = ref["target"]
        assert all(len(names) == K and not seen.intersection(names)
                   for names, _, _ in ranks.values())
        positions = {m: names.index(target) + 1 if target in names else 0
                     for m, (names, _, _) in ranks.items()}
        sensitive = [m for m, (_, certain, possible) in ranks.items()
                     if target in possible - certain]
        rows.append({"operation": op, "kind": kind, "eligible": 20 - len(seen),
                     "unread_target": target not in seen, "equal_promotions": equal,
                     "equal_lists": ranks["calls"][0] == ranks["owner"][0],
                     "ranks": positions, "tie_sensitive": sensitive})
    return rows


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
