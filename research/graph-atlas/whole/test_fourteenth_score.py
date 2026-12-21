import unittest

import numpy as np
from fourteenth_score import NONE, Check, bonus, ranks


class Score(unittest.TestCase):
    def test_priority(self):
        supply = Check(0, 0, 1, 1, 1)
        stored = Check(0, 0, 0, 1, 0)
        bad = supply._replace(conflicts=1)
        missing = supply._replace(missing=1)
        self.assertEqual(bonus(True, supply, NONE, 1, True), (1, 0.25))
        self.assertEqual(bonus(True, stored, NONE, 1, True), (2, 0.10))
        self.assertEqual(bonus(True, bad, NONE, 1, True), (3, 0.08))
        self.assertEqual(bonus(True, bad, missing, 1, True), (0, 0.0))
        self.assertEqual(bonus(True, bad, missing, 1, False), (1, 0.25))
        self.assertEqual(bonus(False, supply, NONE, 1, False), (0, 0.0))
        self.assertEqual(bonus(True, NONE, NONE, 0, True), (0, 0.0))
        self.assertEqual(bonus(True, missing, NONE, -1, True), (0, 0.0))
        self.assertEqual(bonus(True, supply, bad, 1, True), (1, 0.25))

    def test_tie(self):
        self.assertEqual(
            ranks(np.array([1.0] * 9 + [0.5] * 2)).tolist(), [9] * 9 + [11] * 2
        )


class Inverse(unittest.TestCase):
    def test_opposite_traversals(self):
        import random

        from fourteenth_paths import Step, check
        from fourteenth_verify import replay

        rng = random.Random(1371)
        for _ in range(20000):
            size = rng.randrange(25)
            steps = []
            edges = {}
            for i in range(1, size + 1):
                op = rng.choice(
                    (
                        "argument",
                        "return",
                        "store",
                        "load",
                        "operand",
                        "argument",
                        "return",
                    )
                )
                site = edge = 0
                if op in ("return", "argument"):
                    edge = i
                    site = (
                        rng.choice((0, i + 1))
                        if op == "return"
                        else rng.randrange(size + 2)
                    )
                steps.append(Step(i, i + 1, op, edge, site))
                edges[0, 0, str(i)] = str(i + 1), op, str(edge), str(site)
            edges[0, 0, str(size + 1)] = ("0", "null", "0", "0")
            self.assertEqual((size, *check(steps)), replay(edges, "1", set(), 0, 0))
