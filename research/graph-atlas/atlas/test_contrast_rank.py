import unittest

import numpy as np

from atlas.contrast_rank import orders
from whole.path_mass import CHANNELS, worst


class CheckContrast(unittest.TestCase):
    def setUp(self):
        self.base = np.arange(1, 1001)
        self.allowed = np.ones(1000, dtype=bool)
        self.q = {key: np.zeros(1000, dtype=int) for key in CHANNELS}

    def run_scores(self):
        return {key: worst(v) for key, v in orders(self.base, self.allowed, self.q).items()}

    def test_no_signal(self):
        self.base[9] = 11
        for v in self.run_scores().values():
            np.testing.assert_array_equal(v, self.base)

    def test_escape(self):
        for v in self.q.values():
            v[-1] = 3
        scores = self.run_scores()
        self.assertGreater(scores["half"][-1], 10)
        self.assertLessEqual(scores["full"][-1], 10)
        self.assertEqual(scores["contrast"][-1], 1)
        self.assertEqual(scores["contrast"][9], 11)

    def test_complementary(self):
        self.q["exact"][-2] = 7
        self.q["call"][-1] = 7
        self.allowed[0] = False
        for v in self.q.values():
            v[0] = 100
        scores = self.run_scores()
        self.assertEqual(scores["contrast"][0], 3)
        np.testing.assert_array_equal(scores["contrast"][-2:], [1, 2])
        np.testing.assert_array_equal(scores["half"], self.base)
        self.assertEqual(scores["source"][-1], 1000)
        self.assertEqual(scores["call"][-2], 1000)

    def test_competing_context(self):
        self.q["exact"][-2:] = [100, 50]
        self.q["wide"][-2] = 1000
        scores = self.run_scores()
        self.assertEqual(scores["direct"][-2], 1)
        self.assertEqual(scores["contrast"][-1], 1)
        self.q["exact"] *= 2
        np.testing.assert_array_equal(self.run_scores()["contrast"], scores["contrast"])

    def test_tied_winners(self):
        self.q["exact"][-2:] = 7
        np.testing.assert_array_equal(self.run_scores()["source"], self.base)

    def test_incomplete(self):
        self.base[8] = 8
        with self.assertRaises(ValueError):
            self.run_scores()
        self.base[8] = 9
        self.q.pop("call")
        with self.assertRaises(ValueError):
            self.run_scores()


if __name__ == "__main__":
    unittest.main()
