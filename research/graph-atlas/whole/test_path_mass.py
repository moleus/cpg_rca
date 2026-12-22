import unittest

import numpy as np
from path_mass import CHANNELS, rank, worst


class CheckMass(unittest.TestCase):
    def setUp(self):
        self.base = np.array([3, 2, 2, 0, 0])
        self.ok = np.array([False, True, True, True, False])
        self.zero = {k: [0] * 5 for k in CHANNELS}

    def test_empty(self):
        for scores in rank(self.base, self.ok, self.zero).values():
            np.testing.assert_array_equal(worst(scores), [1, 3, 3, 5, 5])

    def test_both_channels(self):
        self.zero["call"] = [20, 1, 1, 5, 9]
        self.zero["exact"] = [20, 3, 3, 0, 9]
        self.zero["wide"] = [20, 0, 0, 4, 9]
        scores = rank(self.base, self.ok, self.zero)
        x = scores["agreement"]
        self.assertEqual(x[1], x[2])
        self.assertEqual(x[0], 1 / 11)
        self.assertEqual(x[4], 1 / 15)
        self.assertAlmostEqual(x[3], 1 / 15 + 0.5 / 11)
        self.assertAlmostEqual(x[1], 1 / 13 + 0.5 / np.sqrt(12 * 13))
        self.assertEqual(scores["exact"][3], 1 / 15)
        self.assertGreater(scores["data"][3], 1 / 15)

    def test_invalid(self):
        for invalid in ([1], [-1] * 5, [0.1] * 5, [10**10 + 1] * 5):
            with self.assertRaises(ValueError):
                rank(self.base, self.ok, self.zero | {"wide": invalid})
        with self.assertRaises(ValueError):
            rank(self.base, self.ok, {})
        with self.assertRaises(ValueError):
            rank(self.base * np.nan, self.ok, self.zero)

    def test_calls_alone(self):
        self.zero["call"] = [0, 0, 5, 0, 0]
        scores = rank(self.base, self.ok, self.zero)
        np.testing.assert_array_equal(worst(scores["agreement"]), worst(self.base))
        self.assertGreater(scores["call"][2], scores["call"][1])
