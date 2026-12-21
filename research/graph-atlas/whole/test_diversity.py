import unittest

import numpy as np
from diversity import measure


class Diversity(unittest.TestCase):
    def cases(self, paths, scores, target):
        rows = [f"dir/{k}.java:{i}-{i} go" for i, k in enumerate(paths)]
        y = np.arange(len(paths)) == target
        return {
            (r["unit"], r["keep"]): r
            for r in measure(rows, np.asarray(scores, float), y)
        }

    def test_move(self):
        results = self.cases("aaaaaabcdefg", range(12, 0, -1), 11)
        self.assertEqual(results["file", 0]["rank"], 7)
        self.assertEqual(results["file", 5]["rank"], 11)
        self.assertEqual(results["name", 0]["rank"], 12)
        self.assertEqual(results["pair", 0]["rescued"], 1)

    def test_loss(self):
        results = self.cases("aabcdefghijk", range(12, 0, -1), 1)
        self.assertEqual(results["file", 0]["rank"], 12)
        self.assertEqual(results["file", 0]["displaced"], 1)
        self.assertEqual(results["file", 5]["rank"], 2)

    def test_worst_ties(self):
        results = self.cases("aabcdefghijk", [4, 4, 3, 3, 3, 3, 3, 3, 2, 2, 2, 2], 9)
        self.assertEqual(results["file", 0]["rank"], 12)
        self.assertEqual(results["file", 0]["after"], 8)
        self.assertEqual(results["file", 5]["rank"], 12)
        results = self.cases("aaaa", [0, 0, 0, 0], 1)
        self.assertEqual(results["file", 0]["rank"], 4)

    def test_reference(self):
        rng = np.random.default_rng(42)
        for _ in range(90):
            paths = rng.integers(0, 7, 30)
            scores = rng.integers(0, 8, 30)
            t = rng.integers(0, 30)
            result = self.cases(paths, scores, t)
            for keep in (0, 5):
                scores2 = [
                    (int(sum(scores >= s) <= keep or max(scores[paths == p]) == s), s)
                    for p, s in zip(paths, scores, strict=True)
                ]
                self.assertEqual(
                    result["file", keep]["rank"], sum(s >= scores2[t] for s in scores2)
                )
