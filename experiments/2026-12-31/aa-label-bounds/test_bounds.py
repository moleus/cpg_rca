"""Small exact controls. Only Published reads the pinned metadata."""
import unittest
from fractions import Fraction
from itertools import combinations, product

import bounds as b


def nonempty(values):
    for k in range(1, len(values) + 1):
        for group in combinations(values, k):
            yield set(group)


class Controls(unittest.TestCase):
    def test_exact_sign_enumeration(self):
        for n in range(11):
            outcomes = [abs(sum(signs)) for signs in product([-1, 1], repeat=n)]
            for w in range(n + 1):
                tail = sum(x >= abs(2*w - n) for x in outcomes)
                self.assertEqual(b.exact(w, n-w), Fraction(tail, len(outcomes)))

    def test_joint_nonempty_subsets(self):
        for rule, op in (("any", any), ("all", all)):
            for symbols in product(sorted(b.PAIRS), repeat=4):
                def score(indices):
                    return tuple(int(op(symbols[i][arm] for i in indices)) for arm in (0, 1))
                full, options = b.targets(symbols, rule)
                self.assertEqual(full, {score(range(4))})
                self.assertEqual(options, {score(s) for s in nonempty(range(4))})
            with self.assertRaises(ValueError):
                b.targets([], rule)

    def test_tied_cutoff_and_unknown_target(self):
        # One place left at k=2, ties broken independently. Same labels in both arms.
        left = [{"a", x} for x in "bc"]
        right = [{"a", x} for x in "cd"]
        unknown = [{x} for x in "abcde"]  # includes e outside both lists
        for rule in ("any", "all"):
            def score(target, selected):
                return int(bool(target & selected) if rule == "any" else target <= selected)
            def possibilities(labels):
                return {(score(t, x), score(t, y)) for t, x, y in product(labels, left, right)}
            tied = possibilities([{"a", "b"}, {"a", "d"}])
            self.assertEqual(tied, {(1, 1)} if rule == "any" else b.PAIRS - {(1, 1)})
            free = possibilities(unknown)
            self.assertEqual(free, b.PAIRS)
            # With identical lists the same unknown label cannot create discordance.
            self.assertEqual({(score(t, left[0]), score(t, left[0])) for t in unknown}, b.EQUAL)
            rows = [(tied, set()), (free, set()), ({(0, 1)}, set())]
            self.check_oracle(rows)

    def check_oracle(self, rows):
        brute = set()
        for assignment in product(*(a | extra for a, extra in rows)):
            if sum(p not in a for p, (a, _) in zip(assignment, rows)) <= 1:
                brute.add((sum(y > x for x, y in assignment), sum(x > y for x, y in assignment)))
        self.assertEqual(b.discordances(rows), brute)
        margins = [w - l for w, l in brute]
        self.assertEqual(b.limits(rows, lambda x, y: y-x), (min(margins), max(margins)))

    def test_full_product_and_one_replacement(self):
        for sets in product(nonempty(b.PAIRS), repeat=3):
            self.check_oracle([(s, set()) for s in sets])
            self.check_oracle([(s, b.PAIRS - s) for s in sets])

    def test_tied_pairs_do_not_imply_independent_margins(self):
        rows = [(b.EQUAL, set())] * 5
        self.assertEqual(b.limits(rows, lambda a, _: a), (0, 5))
        self.assertEqual(b.limits(rows, lambda a, c: c-a), (0, 0))
        self.assertEqual(b.discordances(rows), {(0, 0)})


class Published(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {(r["sample"], r["k"], r["rule"], r["scenario"]): r
                    for r in [*b.cohorts(), *b.d_tables()]}

    def test_q_singleton_support(self):
        worlds = b.read("Q/conditional-B.json")["two_singletons"]
        self.assertEqual(len({(w["Compress15"], w["Compress30"]) for w in worlds}), 16)
        for rule, scenario in product(("any", "all"), ("c30", "both")):
            expected = {f"{w['wins']}/{w['losses']}" for w in worlds
                        if scenario == "both" or w["Compress15"] == "alt"}
            self.assertEqual(set(self.rows["B", 50, rule, scenario]["wins_losses"].split()), expected)

    def test_observed(self):
        for sample, k, rule, ref, alt, wl in [
            ("B", 50, "any", "33", "35", "2/0"), ("B", 50, "all", "32", "34", "2/0"),
            ("B-repeat", 50, "all", "10", "10", "0/0"), ("J", 10, "any", "20", "22", "2/0"),
            ("J", 10, "all", "18", "21", "3/0"), ("D-M5-G-T", 10, "any", "10", "9", "2/3"),
        ]:
            r = self.rows[sample, k, rule, "proxy"]
            self.assertEqual((r["reference"], r["challenger"], r["wins_losses"]), (ref, alt, wl))

    def test_incomplete_and_exact(self):
        self.assertEqual(self.rows["B", 10, "all", "proxy"]["status"], "outer")
        self.assertEqual(self.rows["D-M5-G-D", 10, "all", "proxy"]["status"], "outer")
        self.assertEqual(self.rows["J", 10, "any", "gaps"]["status"], "outer")
        for rule, minimum in (("any", 0), ("all", 1)):
            row = self.rows["J", 10, rule, "one"]
            self.assertEqual((row["status"], row["delta_min"]), ("sharp-paired", minimum))
            self.assertEqual(self.rows["J", 10, rule, "subset"]["wins_losses"], "2/0 3/0")
