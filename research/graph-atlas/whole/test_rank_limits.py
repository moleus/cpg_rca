import itertools
import unittest

import choice
import numpy as np
import rank_limits as limits


def problem(n, y):
    rows = [["k", str(i), "name", "1", ""] + ["0"] * 20 for i in range(n)]
    scores = {k: np.ones(n) for k in limits.BASE}
    scores["fusion"] = sum(1 / (10 + choice.worst(scores[k])) for k in limits.CORE)
    return rows, scores, np.zeros((n, 5)), np.isin(np.arange(n), y)


class TestLimits(unittest.TestCase):
    def test_incomparable(self):
        x = np.array([[2, 1], [1, 2], [1, 1], [1, 1], [0, 3]])
        bounds = list(limits.witnesses(x, np.ones(5, bool)))
        self.assertEqual(
            bounds, [(0, 1, 1), (1, 1, 1), (2, 4, 2), (3, 4, 2), (4, 1, 1)]
        )
        for i, size, equal in bounds:
            oracle = (x >= x[i]).all(axis=1)
            self.assertEqual(choice.worst(oracle.astype(float))[i], size)
            for w in itertools.product(range(4), repeat=2):
                self.assertGreaterEqual(choice.worst(x @ w)[i], size)
            self.assertEqual(int((x == x[i]).all(axis=1).sum()), equal)

    def test_cutoff(self):
        for size in (10, 11):
            d, edits = limits.analyze(*problem(size, [5, 6]))
            self.assertEqual(len(edits), 2)
            self.assertEqual(set(d.values()), {size})

    def test_path_support(self):
        rows, scores, text, y = problem(12, [3])
        text[3, 0] = 2
        rows[3][18] = "2"
        d, _ = limits.analyze(rows, scores, text, y)
        self.assertEqual((d["seven"], d["wider"], d["agreement"]), (12, 1, 1))
        rows[3][15] = "1"
        self.assertEqual(limits.analyze(rows, scores, text, y)[0]["agreement"], 12)

    def test_unmapped(self):
        d, edits = limits.analyze(*problem(11, []))
        self.assertEqual(set(d.values()), {0})
        self.assertEqual(edits, [])

    def test_reject_nan(self):
        with self.assertRaises(ValueError):
            list(limits.witnesses(np.array([[np.nan]]), np.array([True])))
