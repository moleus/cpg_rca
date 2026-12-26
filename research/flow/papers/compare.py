"""python compare.py RANKS [TITLE PART of last.py]: every published method against our graph with the same information, 711 bugs. The rules are in RULES.md."""

import csv
import re
import sys
from collections import defaultdict
from math import ceil, comb, floor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent)]

import last

OURS = {"all": "all.tsug", "lines10": "logs10.tsupgl", "logs10": "logs10.tsupgl", "lines30": "logs30.tsupgl", "logs30": "logs30.tsupgl", "ran": "ran.tsugn", "tests": "ran.tsugn"}
TEXT = {"all": "all.tsu", "lines10": "lines10.tsup", "lines30": "lines30.tsup", "ran": "ran.tsun", "tests": "ran.tsun"}          # our ranker without the graph
PRIMARY = {"P1": ["lines10." + x for x in ("bm25", "buglocator", "bluir", "pathidea", "slice", "thin")], "P2": ["tests." + x for x in ("ochiai", "dstar", "prfl-ochiai", "prfl-dstar")]}
SAME = {"lines10.sbest": "logs10.tsupgln"}                      # knows the runs of the passing tests as well
CUTS = (1, 3, 5, 10, 20, 50, 100)
OLD = {"Chart": 26, "Closure": 133, "Lang": 65, "Math": 106, "Time": 27}


def read(folder):
    names = ("hard", "n", "place", "read", "far", "field", "production", "other", "above", "equal", "causes")
    return {f.stem: {r[0]: dict(zip(names, map(int, r[1:]))) for r in csv.reader(open(f))} for f in sorted(Path(folder).rglob("*.csv"))}


def found(table, names):
    return [sum(0 < table[n]["place"] <= q for n in names) for q in CUTS]


def chance(r, q):
    """Chance that a cause is among the first q when methods with equal scores stand in random order."""
    if not r["place"] or "above" not in r:
        return float(0 < r["place"] <= q)
    drawn = min(q - r["above"], r["equal"])
    return 1 - comb(r["equal"] - r["causes"], drawn) / comb(r["equal"], drawn) if drawn > 0 else 0.0


def expected(table, names):
    return [sum(chance(table[n], q) for n in names) for q in CUTS[:4]]


def in_random_order(ranks, ours, other, names, first=5):
    """Our worst place against the expected one of the other method: (expected gains, losses, McNemar p with both rounded in favour of the other, sign flips by project)."""
    mine = {n: float(0 < ranks[ours][n]["place"] <= first) for n in names}
    his = {n: chance(ranks[other][n], first) for n in names}
    up, down = sum(mine[n] * (1 - his[n]) for n in names), sum((1 - mine[n]) * his[n] for n in names)
    a, b = floor(up + 1e-9), ceil(down - 1e-9)
    p = min(1.0, 2 * sum(comb(a + b, i) for i in range(min(a, b) + 1)) / 2 ** (a + b)) if a + b else 1.0
    gain = defaultdict(float)
    for n in names:
        gain[n.rsplit("-", 1)[0]] += mine[n] - his[n]
    g = np.array([v for v in gain.values() if abs(v) > 1e-9])
    signs = np.array(np.meshgrid(*[[1, -1]] * len(g))).reshape(len(g), -1) if len(g) else np.ones((1, 1))
    return up, down, p, float(np.mean(np.abs(g @ signs) >= abs(g.sum()) - 1e-9)) if len(g) else 1.0


def against(ranks, ours, other, names, first=5):
    text = last.compare(ranks, ours, other, names, lambda r: 0 < r["place"] <= first)
    return text, *map(float, re.search(r"McNemar p (\S+), by project p (\S+)", text).groups())


def short(ranks):
    """One line for every method: its best variant by the count that is better for it, the worst place or the expected one."""
    parts = zip(("hard bugs", "cause three or more steps away", "failing line in the code of the project"), (part for _, part in last.PARTS))
    for title, part in parts:
        for pool, ours in OURS.items():
            if ours not in ranks:
                continue
            names = [n for n, r in ranks[ours].items() if part(r)]
            place = lambda k: "/".join(map(str, found(ranks[k], names)[:5]))
            print(f"\n{title}, {pool}, {len(names)} bugs   first 1/3/5/10/20 (worst place), first 1/3/5/10 (random order), our wins and losses at 5, p of McNemar, p by project\n  {ours:28s} {place(ours)}")
            if TEXT.get(pool) in ranks:
                print(f"  {TEXT[pool]:28s} {place(TEXT[pool])}   our ranker without the graph")
            family = defaultdict(list)
            for k in ranks:
                method = re.sub("-(line|logs|near|files|queue|wider|table).*", "", k)
                if k.split(".")[0] == pool and not re.search(r"\.ts[a-z]*(-corrected)?$|distance", k) and all(n in ranks[k] for n in names):
                    family[method].append(k)
            best = {m: max(ks, key=lambda k: expected(ranks[k], names)[2]) for m, ks in family.items()}
            for m, k in sorted(best.items(), key=lambda x: -expected(ranks[x[1]], names)[2]):
                up, down, pm, pp = in_random_order(ranks, ours, k, names)
                print(f"  {k:28s} {place(k):22s} {'/'.join(f'{x:.0f}' for x in expected(ranks[k], names)):18s} +{up:.0f} -{down:.0f}  {pm:.2g}  {pp:.2g}")


def main(folder):
    ranks = read(folder)
    short(ranks)
    for title, part in last.PARTS:
        print("\n" + title)
        for pool, ours in OURS.items():
            if ours not in ranks:
                print("no ranks of", ours)
                continue
            for k in [ours] + [k for k in (TEXT.get(pool),) if k in ranks]:
                print(f"  {k:26s} {'/'.join(map(str, found(ranks[k], [n for n, r in ranks[k].items() if part(r)])))}" + "   the ranker without the graph" * (k != ours))
            for k in sorted(ranks):
                if k.split(".")[0] == pool and k.split(".")[1][0] != "t" or k.split(".")[0] == pool and re.match(r"thin", k.split(".")[1]):
                    own = SAME.get(k, ours)
                    names = [n for n, r in ranks[own].items() if part(r) and n in ranks[k]]
                    if names:
                        print(f"    {k:24s} {'/'.join(map(str, found(ranks[k], names))):32s} random order {'/'.join(f'{x:.1f}' for x in expected(ranks[k], names)):24s} of {len(names)}   {'ours' if own == ours else own} first 5: "
                              f"{against(ranks, own, k, names)[0]};   first 1: {against(ranks, own, k, names, 1)[0]}")
    hard = last.PARTS[0][1]
    for k in ("ran.tsugn", "logs10.tsupgln"):
        if k in ranks and k + "-corrected" in ranks:
            names = [n for n, r in ranks[k].items() if hard(r) and n in ranks[k + "-corrected"]]
            print(f"\n{k} with the share of normal runs counted again: {found(ranks[k], names)[2]} -> {found(ranks[k + '-corrected'], names)[2]}, {against(ranks, k + '-corrected', k, names)[0]}")
    print("\nPrimary, 711 bugs, first 5. Ours: worst place. The method: worst place among equal scores / expected number with equal scores in random order.")
    for label, methods in PRIMARY.items():
        for order, test in (("worst place", lambda o, k, names: against(ranks, o, k, names)[1:]), ("random order", lambda o, k, names: in_random_order(ranks, o, k, names)[2:])):
            got = []
            for k in methods:
                ours = OURS[k.split(".")[0]]
                if k in ranks and ours in ranks:
                    names = [n for n, r in ranks[ours].items() if hard(r) and n in ranks[k]]
                    size = lambda v: (expected if order[0] == "r" else found)(ranks[v], [n for n in names if n in ranks[v]])[2]
                    best = max([v for v in ranks if v == k or v.startswith(k + "-")], key=size)
                    got.append((*test(ours, k, names), k, ours, best, size(k), size(best), names))
            worst = 0.0
            for i, (p, by, k, ours, best, a, b, names) in enumerate(sorted(got, key=lambda x: x[:2])):
                worst = max(worst, min(1.0, p * (len(got) - i)))
                pb, byb = test(ours, best, [n for n in names if n in ranks[best]])
                mine = found(ranks[ours], names)[2]
                win = max(worst, by, pb, byb) < 0.05 and mine > max(a, b)
                print(f"{label} {order}: {ours} {mine} against {k} {a:.1f} of {len(names)}, Holm {worst:.2g}, by project {by:.2g}; best variant {best} {b:.1f}, p {pb:.2g}, by project {byb:.2g}"
                      f"  ->  {'better' if win else 'NOT shown to be better'}")
    print("\nWithout any training, 711 bugs, first 5: distances of our graph (+) against the methods and their variants (-)")
    for ours in ("logs10.distance", "logs10.slice-queue"):
        for k in sorted(ranks):
            if ours in ranks and k.startswith("lines10.") and not k.startswith("lines10.ts"):
                names = [n for n, r in ranks[ours].items() if hard(r) and n in ranks[k]]
                print(f"  {ours} {found(ranks[ours], names)[2]} against {k} {found(ranks[k], names)[2]}: {against(ranks, ours, k, names)[0]}")
    print("\nBugs that PRFL reported on, middle place, first 1/3/5 (paper: ochiai 73/172/215, prfl-ochiai 104/195/244, dstar 73/171/209, prfl-dstar 104/193/235, of 357)")
    for k in ("ochiai", "prfl-ochiai", "dstar", "prfl-dstar"):
        t = ranks.get("middle." + k, {})
        names = [n for n in t if int(n.rsplit("-", 1)[1]) <= OLD.get(n.rsplit("-", 1)[0], 0)]
        print(f"  {k:12s} {found(t, names)[:3]} of {len(names)}")
    same = [n for n in ranks.get("tests.ochiai-table", {}) if n in ranks.get("tests.ochiai", {})]
    print("Ochiai from the new table and from the old records, first 5:", found(ranks.get("tests.ochiai-table", {}), same)[2], found(ranks.get("tests.ochiai", {}), same)[2], "of", len(same))


if __name__ == "__main__":
    main(sys.argv[1])
