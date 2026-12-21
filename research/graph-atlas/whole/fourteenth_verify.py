"""Recompute the gated and unchecked rankings without importing the scorer.

The stack here runs in the opposite direction. Read the sparse witness edges
as the source of truth, never the saved path attributes or bonus labels.
"""

import csv
import gzip
import lzma
from collections import Counter, defaultdict
from itertools import groupby, pairwise
from pathlib import Path

BASE = Path(__file__).parent / "results" / "fourteenth"
VIEWS = ("prior", "all")


def groups(name):
    with lzma.open(BASE / (name + ".tsv.xz"), "rt") as f:
        reader = csv.reader(f, delimiter="\t")
        next(reader)
        for key, rows in groupby(reader, lambda r: r[0]):
            yield key, list(rows)


class Sparse:
    def __init__(self, name):
        self.items = groups(name)
        self.head = next(self.items, None)

    def get(self, key):
        if self.head is None or self.head[0] != key:
            return []
        rows = self.head[1]
        self.head = next(self.items, None)
        return rows


def replay(links, start, used, view, mode):
    pending = []
    conflict = missing = matched = 0
    relations = []
    n = start
    while n:
        cur = (view, mode, n)
        used.add(cur)
        parent, op, edge, site = links[cur]
        if parent == "0":
            assert op == "null" and site == "0" and edge == "0"
            break
        relations.append(op)
        assert len(relations) <= 24
        if op in ("argument", "return"):
            assert int(edge) > 0
            missing += site == "0"
            if op == "argument":
                pending.append(site)
            else:
                assert site == "0" or site == parent
                if pending:
                    entry = pending.pop()
                    if "0" not in (entry, site):
                        matched += entry == site
                        conflict += entry != site
        else:
            assert site == edge == "0"
            if op in ("load", "store"):
                pending = []
        n = parent
    stored = ("store", "load") in pairwise(relations)
    supplied = stored and relations[:1] == ["argument"]
    return (len(relations), conflict, missing, matched, int(stored), int(supplied))


def reconstruct(rows, paths, v):
    offset = {"prior": 5, "all": 15}[v]
    scores = [[], []]
    kinds = [[], []]
    for r in rows:
        prior = float(r[4] or "0")
        fields = r[offset : offset + 10]
        active = r[3] == "1" and fields[0] == "0"
        value, receiver = (
            paths.pop((v, r[1], mode), (-1, 0, 0, 0, 0, 0)) for mode in ("0", "1")
        )
        assert value[0] == int(fields[1]) and receiver[0] == int(fields[2])
        assert value[4:] == tuple(map(int, fields[7:9]))
        for j in (0, 1):
            # Candidate bonus assignment in ascending priority.
            amount, kind = 0.0, "none"
            if active:
                if receiver[0] >= 1 and not (j and any(receiver[1:3])):
                    amount, kind = 0.32 / (receiver[0] + 3), "receiver"
                if not (j and any(value[1:3])):
                    if value[4]:
                        amount, kind = 0.1, "stored"
                    if value[5]:
                        amount, kind = 0.25, "supplied"
            scores[j].append(prior + amount)
            kinds[j].append(kind)
    return scores, kinds


def positions(scores):
    count = 0
    result = {}
    for score, freq in sorted(Counter(scores).items(), reverse=True):
        count += freq
        result[score] = count
    return [result[x] for x in scores]


def main():
    assert __debug__
    with (BASE / "site-cases.csv").open() as f:
        cases = {(r["issue"], r["view"]): r for r in csv.DictReader(f)}
    with (BASE / "stock.csv").open() as f:
        stock = {(r["issue"], r["view"]): r for r in csv.DictReader(f)}
    assert len(cases) == len(stock) == 932 and stock.keys() == cases.keys()
    labels = defaultdict(set)
    with gzip.open(BASE / "targets.tsv.gz", "rt") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            labels[r["issue"]].add(r["method"])
    starts, steps, decisions = map(Sparse, ("starts", "steps", "decisions"))
    totals = Counter()
    for key, rows in groups("methods"):
        links = {}
        for _, v, m, node, *rest in steps.get(key):
            assert (v, m, node) not in links
            links[v, m, node] = rest
        used = set()
        paths = {}
        for _, v, i, m, n, *attrs in starts.get(key):
            rec = replay(links, n, used, v, m)
            assert rec == tuple(map(int, attrs)) and (v, i, m) not in paths
            paths[v, i, m] = rec
        assert used == links.keys()
        facts = decisions.get(key)
        lookup = {(r[1], r[2]): r[3:] for r in facts}
        assert len(lookup) == len(facts)
        freq = Counter(r[2] for r in rows)
        targets = [
            i for i, r in enumerate(rows) if freq[r[2]] == 1 and r[2] in labels[key]
        ]
        totals.update(
            reports=1,
            methods=len(rows),
            steps=len(used),
            paths=len(paths),
            decision_rows=len(facts),
        )
        for v in VIEWS:
            rec = cases.pop((key, v))
            receipt = stock.pop((key, v))
            assert sum(k[0] == v for k in links) == int(receipt["used"])
            assert sum(k[0] == v for k in paths) == int(receipt["starts"])
            assert int(rec["pool"]) == len(rows) and int(rec["mapped"]) == len(targets)
            scores, kinds = reconstruct(rows, paths, v)
            ranks = [positions(channel) for channel in scores]
            for j, name in enumerate(("unchecked", "checked")):
                assert min((ranks[j][i] for i in targets), default=0) == int(rec[name])
                for kind in ("none", "supplied", "stored", "receiver"):
                    assert kinds[j].count(kind) == int(rec[name + "_" + kind])
                    assert sum(kinds[j][i] == kind for i in targets) == int(
                        rec[name + "_" + kind + "_edits"]
                    )
            assert int(rec["discounted"]) == sum(
                x != y for x, y in zip(*scores, strict=True)
            )
            assert int(rec["discounted_edits"]) == sum(
                scores[0][i] != scores[1][i] for i in targets
            )
            for i, r in enumerate(rows):
                if (
                    i not in targets
                    and min(ranks[0][i], ranks[1][i]) > 10
                    and kinds[0][i] == "none"
                ):
                    continue
                actual = lookup.pop((v, r[1]))
                assert int(actual[0]) == int(i in targets) and float(
                    actual[1]
                ) == float(r[4] or 0)
                for j in (0, 1):
                    kind, score, rank = actual[2 + 3 * j : 5 + 3 * j]
                    assert (
                        kind == kinds[j][i]
                        and float(score) == scores[j][i]
                        and int(rank) == ranks[j][i]
                    )
        assert not paths and not lookup
    assert (
        not cases and not stock and not any(g.head for g in (starts, steps, decisions))
    )
    print("independent forward verification", dict(totals))


if __name__ == "__main__":
    main()
