import unittest

import numpy as np

from whole.prefix56 import common, order, predict


class PrefixTest(unittest.TestCase):
    def test_equal_and_locked(self):
        ref = np.array([1, 3, 3, 4, 5, 6, 8, 8])
        mask = np.array([False] * 6 + [True, True])
        self.assertEqual(order(ref, mask, 5).tolist(), [1, 3, 3, 4, 5, 8, 7, 7])
        self.assertEqual(order(ref, mask, 0).tolist(), [3, 5, 5, 6, 7, 8, 2, 2])
        self.assertTrue(np.array_equal(ref, order(ref, mask, 8)))

    def test_crossing_cut_and_unresolved(self):
        ref = np.array([2, 2, 3, 4, 6, 6, 7])
        depths = np.array([[-1, -1, 1, 2, 3, 3], [-1, -1, -1, -1, 41, -1]])
        out = predict(depths, {"registered": ref, "distant": ref})
        self.assertEqual(out["registered_data5"].tolist(), [2, 2, 3, 4, 5, 6, 7])
        self.assertEqual(out["distant_farData5"].tolist(), [2, 2, 3, 4, 5, 6, 7])
        self.assertEqual(out["distant_calls5"].tolist(), ref.tolist())

    def test_empty_and_sparse(self):
        ref = np.arange(1, 13)
        empty = np.zeros(12, dtype="u1")
        self.assertTrue(np.array_equal(common(ref, empty), ref))
        marks = empty.copy()
        marks[-1] = 4
        self.assertEqual(common(ref, marks)[-1], 1)
        out = predict(np.full((2, 12), -1), {"registered": ref, "distant": ref}, (marks, empty))
        self.assertEqual(out["common5"][-1], 1)
        self.assertEqual(out["commonShift5"][-1], 12)
        self.assertTrue(np.array_equal(out["registered_data5"], ref))
