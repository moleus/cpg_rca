import unittest

import numpy as np

from atlas.distance_rank import score
from atlas.twentieth_policy import PRIMARY_MODEL, apply, groups
from whole.choice import HEADER
from whole.path_mass import worst


class Twentieth(unittest.TestCase):
    def setUp(self):
        self.rows = []
        for key in ("1", "2", "3", "4", "5", "6", "u1"):
            r = ["0"] * len(HEADER)
            r[:4] = ["", key, "unused", "1"]
            r[HEADER.index("all_deep_receiver")] = "-1"
            self.rows.append(r)
        self.rows[4][3] = "0"
        self.rows[5][HEADER.index("all_role")] = "2"
        self.d = np.array([[1, 2, 3, -1, 5, 6], [-1] * 6])
        self.base = np.array([4, 3, 1, 1, 5, 6, 8])

    def test_registry(self):
        self.assertEqual(list(groups().values()).count("separate"), 31)
        self.assertEqual(PRIMARY_MODEL, "distant")

    def test_tied_unmatched(self):
        v = apply(self.rows, self.base, self.d)[PRIMARY_MODEL]
        self.assertEqual(worst(v).tolist(), [6, 7, 2, 2, 5, 4, 3])

    def test_both_remote_bins(self):
        rng = np.random.default_rng(16)
        mask = np.array([True] * 4 + [False] * 3)
        empty = np.zeros(7, dtype=bool)
        for _ in range(100):
            self.d[0] = rng.choice([-1, 1, 2, 3, 6], size=6)
            values = rng.integers(-2, 4, size=7)
            got = apply(self.rows, values, self.d)[PRIMARY_MODEL]
            full = np.append(self.d[0], -1)
            ref = score(worst(values), mask, full, empty, empty, empty, 1)
            np.testing.assert_array_equal(got, ref["remote"])

    def test_input_guards(self):
        for i, col, val in [(1, 0, "REPORT"), (0, 1, "2"), (6, 1, "7"), (0, HEADER.index("all_deep_receiver"), "2")]:
            rows = [r.copy() for r in self.rows]
            rows[i][col] = val
            with self.assertRaises(ValueError):
                apply(rows, self.base, self.d)
        for d in (self.d[:, :-1], self.d[:1], self.d * 0, self.d.astype(float)):
            with self.assertRaises(ValueError):
                apply(self.rows, self.base, d)


if __name__ == "__main__":
    unittest.main()
