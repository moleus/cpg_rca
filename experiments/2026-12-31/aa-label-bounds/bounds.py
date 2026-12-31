"""Partial identification from pinned published tables. Python 3.12, stdlib."""
import csv
import hashlib
import io
import json
import subprocess
import sys
from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from math import comb

SOURCES = {
    "B": ("b5c2b1388d312e16b798d3a7bc7eb018d737c756", "b-recall"),
    "J": ("917d77c4f2560f2e05ecb62642ae2f86cfce8710", "j-recall-generalization"),
    "Q": ("4397ad99e1c164728deb8ecfb196c275a5873293", "q-ground-truth"),
    "D": ("877aed980468367069ab1e627e43713f18fa8a1c", "d-null"),
}
DIGESTS = {
    "B/paired.csv": "5d73121d782059642897721e0d5ba13c96e7b145ff77f44287539ee479e3c823",
    "B/replication/paired.csv": "1f77dee9485f9c9c85b26a09633f9f8aab8abc4c329cd49a72492cfe5e31e60a",
    "J/paired.csv": "5c0e8e99b03056cdb8e4637789f75bc8148fb91307b577dd7136e21f3b19acb7",
    "Q/snapshots.json": "f43cd3249df0fbb6ed72c87b99184b3d9ffc46bdb0b9d19b94428aabb3c83f74",
    "Q/extended.json": "22f11880fe6eaf0399c1dcc52decf97c6784001b73f4c65498d87e4d4ead579e",
    "Q/conditional-B.json": "fb59c626901f0d3a9acd97f45af7347b2a35776e04fb7572c2923f6d3851458a",
    "D/summary.json": "25e64c8a46a258bff9a4c4f3387193ca67fa34743668a5fc6876bc90e29be0ff",
}
A = "CF_anchor_cap"
PAIRS = set(product((0, 1), repeat=2))  # (reference hit, challenger hit)
EQUAL = {(0, 0), (1, 1)}


def read(key):
    source, file = key.split("/", 1)
    sha, folder = SOURCES[source]
    spec = f"{sha}:experiments/2026-12-31/{folder}/results/{file}"
    data = subprocess.check_output(["git", "--no-replace-objects", "cat-file", "blob", spec])
    if hashlib.sha256(data).hexdigest() != DIGESTS[key]:
        raise ValueError(f"Unexpected digest for {spec}")
    if file.endswith(".csv"):
        return list(csv.DictReader(io.StringIO(data.decode())))
    return json.loads(data)


def exact(w, l):
    """Two-sided conditional McNemar. Set p=1 for zero discordances."""
    m = w + l
    return min(Fraction(1), Fraction(2 * sum(comb(m, i) for i in range(min(w, l) + 1)), 2**m))


def limits(rows, value):
    """Each row costs zero for normal options, one for extra options. Budget <= 1."""
    def upper(sign):
        total = gain = 0
        for usual, extra in rows:
            best = max(sign * value(*pair) for pair in usual)
            total += best
            if extra:
                gain = max(gain, max(sign * value(*pair) for pair in extra) - best)
        return sign * (total + gain)
    return upper(-1), upper(1)


def discordances(rows):
    states = {(0, 0, 0)}
    for usual, extra in rows:
        options = {(b > a, a > b, (a, b) not in usual) for a, b in usual | extra}
        states = {(w + win, l + loss, spent + cost) for w, l, spent in states
                  for win, loss, cost in options if spent + cost <= 1}
    return {(w, l) for w, l, _ in states}


def summarize(source, k, rule, mode, kind, rows):
    wl = discordances(rows)
    ps = [exact(*s) for s in wl]
    lo, hi = limits(rows, lambda a, b: b - a)
    if (lo, hi) != (min(w-l for w, l in wl), max(w-l for w, l in wl)):
        raise ValueError("Formula and attainable counts disagree")
    return dict(sample=source, k=k, rule=rule, scenario=mode, status=kind,
                n=len(rows), reference=span(limits(rows, lambda a, b: a)),
                challenger=span(limits(rows, lambda a, b: b)), delta_min=lo, delta_max=hi,
                pp_min=f"{100*lo/len(rows):.4f}", pp_max=f"{100*hi/len(rows):.4f}",
                p_min=min(ps), p_max=max(ps),
                wins_losses=" ".join(f"{w}/{l}" for w, l in sorted(wl)))


def span(interval):
    a, b = interval
    return str(a) if a == b else f"{a}..{b}"


def targets(pairs, rule):
    """Joint outcomes for the full proxy and for all nonempty subsets."""
    if not pairs or rule not in {"any", "all"}:
        raise ValueError("Nonempty labels and a known rule required")
    op = max if rule == "any" else min
    full = tuple(map(op, zip(*pairs)))
    partial = set()
    for x, y in set(pairs):
        partial |= {(op(a, x), op(b, y)) for a, b in partial} | {(x, y)}
    return {full}, partial


@dataclass
class Case:
    fixed: set
    subset: set
    changed: bool | None
    gap: bool
    name: str = ""
    incomplete: bool = False

    def options(self, mode, certain_only=False):
        usual = self.fixed if mode in ("proxy", "one") else self.subset
        extra = set()
        relaxed = self.incomplete and len(usual) > 1
        flagged = self.gap and self.name != "Compress15"
        if mode == "gap0" and flagged:
            usual = usual | {(0, 0)}
        if (mode == "one" or (mode == "gaps" and flagged)
                or (mode in ("c30", "both") and self.name == "Compress30")
                or (mode == "both" and self.name == "Compress15")):
            # Both lists have a common first element and the universe exceeds 2k.
            free = EQUAL if self.changed is False or (certain_only and self.changed is None) else PAIRS
            relaxed |= self.changed is None
            if mode == "one":
                extra = free - usual
            else:
                usual = usual | free
        return (usual, extra), relaxed


def b_case(r, k, rule, names):
    n = int(r["n_gold"])
    a, b = (int(r[s + "_targets"]) for s in ("BM25", A))
    plus, minus = (int(r[A + "_" + t + "_true"]) for t in ("added", "lost"))
    first = tuple(int(r[s + "_first"]) for s in ("BM25", A))
    counts = [n-a-plus, plus, minus, a-minus]  # 00, 01, 10, 11 at 50
    assert min(counts) >= 0 and b == a + plus - minus and int(r["n_methods"]) > 2*k
    assert [f <= 50 for f in first] == [a > 0, b > 0]
    changed = bool(int(r[A + ("_added" if k == 50 else "_top10_changed")]))
    incomplete = False
    if k == 50:
        pairs = [p for p, count in zip(sorted(PAIRS), counts) if count]
        fixed, subset = targets(pairs, rule)
    else:
        hit = tuple(int(f <= k) for f in first)
        fixed = subset = {hit}
        if n > 1 and any(hit):
            incomplete = True
            # Relax unavailable target ranks. A non-promoted target can only
            # move down or stay still. Equal top-ten sets force agreement.
            promoted = int(r[A + "_promoted"]) - int(r[A + "_promoted_false"])
            subset = {(x, y) for x, y in PAIRS if x <= hit[0] and y <= hit[1]
                      and (changed or x == y) and (promoted or y <= x)}
            if rule == "all":
                possible = [c == n and f + n - 1 <= k for c, f in zip((a, b), first)]
                fixed = {(x, y) for x, y in subset if x <= possible[0] and y <= possible[1]}
    assert changed or subset <= EQUAL
    return Case(fixed, subset, changed, bool(int(r["has_gap"])), names.get(r["case"], ""), incomplete)


def j_case(r, k, rule):
    ranks = [list(map(int, r[s].split())) for s in ("BM25", A)]
    assert int(r["methods"]) > 2*k
    for v in ranks:
        assert len(v) == int(r["targets"]) > 0 and 1 <= min(v) <= max(v) <= 51
        assert len(set(v) - {51}) == len(v) - v.count(51)
    pairs = [(int(x <= k), int(y <= k)) for x, y in zip(*ranks)]
    entries = int(r[A + "_entries"])
    changed = bool(entries)
    if k == 10:
        promotions = int(r[A + "_promotions"])
        changed = False if not promotions else None
        if set(pairs) - EQUAL:
            changed = True
        # If every promotion entered from outside 50, a delayed top-ten
        # target proves one such entrant occupied a top-ten slot.
        if entries == promotions and any(x <= k and x < y for x, y in zip(*ranks)):
            changed = True
    assert changed is not False or set(pairs) <= EQUAL
    return Case(*targets(pairs, rule), changed, bool(int(r["insertions"])))


def cohorts():
    b = read("B/paired.csv")
    rep = read("B/replication/paired.csv")
    j = read("J/paired.csv")
    assert len({r["case"] for r in b + rep}) == len(b + rep) == 54
    assert len({r["id"] for r in j}) == len(j) == 58
    q = read("Q/snapshots.json")
    names = {}
    for case, (direct, gap) in {"Compress15": (1, 0), "Compress30": (0, 1),
                                "Collections8": (1, 1)}.items():
        s = q[case]
        assert (s["direct"], s["gap_only"]) == (direct, gap)
        r, = [r for r in b if r["case"] == s["paired_key"]]
        assert int(r["n_gold"]) == direct + gap and r["has_gap"] == "1"
        names[r["case"]] = case
    assert read("Q/extended.json")["Compress15"]["minima_executable"]["empty different equal"] == ["NC"]
    for sample, table in [("B", b), ("B-repeat", rep),
                          ("J", [r for r in j if r["cohort"] == "confirmed"]),
                          ("J-proposal", [r for r in j if r["cohort"] == "proposal"])]:
        is_b = sample.startswith("B")
        for k, rule in product((50, 10), ("any", "all")):
            cases = [b_case(r, k, rule, names) if is_b else j_case(r, k, rule) for r in table]
            modes = ["proxy", "subset", "gap0", "gaps", "one"]
            if sample == "B":
                modes += ["c30", "both"]
            for mode in modes:
                rows, relaxed = zip(*(c.options(mode) for c in cases))
                kind = "outer" if any(relaxed) else ("observed" if mode == "proxy" else "sharp")
                if not is_b and kind == "outer":
                    certain = [c.options(mode, certain_only=True)[0] for c in cases]
                    if discordances(certain) == discordances(rows):
                        kind = "sharp-paired"
                yield summarize(sample, k, rule, mode, kind, rows)


def d_tables():
    # Multiplicities in published 2x2 tables, no inferred case identities.
    source = read("D/summary.json")
    for mask, ref in product(("mask5", "mask7"), ("T", "D")):
        e, = [e for e in source[mask]["endpoints"] if e["k"] == 10]
        c = e["tests"]["G-" + ref]
        assert c["both"] + c["loss"] == e[ref] and c["both"] + c["win"] == e["G"]
        cells = [p for p, field in zip(sorted(PAIRS), ("neither", "win", "loss", "both"))
                 for _ in range(c[field])]
        assert len(cells) == e["n"]
        name = f"D-M{mask[-1]}-G-{ref}"
        yield summarize(name, 10, "any", "proxy", "observed", [({p}, set()) for p in cells])
        yield summarize(name, 10, "any", "one", "outer", [({p}, PAIRS - {p}) for p in cells])
        # Only implication known here: all => any, in each arm.
        yield summarize(name, 10, "all", "proxy", "outer",
                        [({(x, y) for x, y in PAIRS if x <= a and y <= b}, set()) for a, b in cells])


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Run without -O so validation is enabled")
    results = [*cohorts(), *d_tables()]
    writer = csv.DictWriter(sys.stdout, fieldnames=results[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(results)
