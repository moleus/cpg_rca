import unittest

import numpy as np

from .eighteenth_policy import HEADER, PRIMARY, family, order, worst


def row(i, distance=2, methods=-1, deep=-1, prod="1"):
    fields = {"id": str(i), "production": prod, "all_raw_exact": distance,
                  "all_raw_methods": methods, "all_deep_receiver": deep}
    return [str(fields.get(k, -1)) for k in HEADER]


class EighteenthTest(unittest.TestCase):
    def test_strata(self):
        self.assertEqual(family("ACE-1"), "separate")
        self.assertEqual(family("MRESOLVER-4"), "related")
        with self.assertRaises(ValueError):
            family("OTHER-4")

    def test_pool_and_boundary_ties(self):
        rows = [row(i, distance=3) for i in range(1, 10)]
        rows += [row(10), row(11), row(12, deep=1), row(13, methods=2)]
        base = np.array([1.0] * 9 + [0.0] * 4)
        scores, counts = order(rows, {"union": base})
        self.assertEqual(counts, {"two": 4, PRIMARY: 2})
        self.assertEqual(list(worst(scores[PRIMARY])), [11] * 9 + [2, 2, 13, 13])
        self.assertEqual(list(worst(scores["two"])), [13] * 9 + [4] * 4)
        self.assertEqual(list(worst(base)), [9] * 9 + [13] * 4)

    def test_no_trigger(self):
        rows = [row(1, prod="0"), row("u1"), row(2, distance=1)]
        base = np.array([3.0, 3.0, 1.0])
        scores, counts = order(rows, {"union": base})
        self.assertEqual(sum(counts.values()), 0)
        self.assertIs(scores[PRIMARY], base)
        with self.assertRaises(ValueError):
            order(rows, {"union": base[:-1]})
