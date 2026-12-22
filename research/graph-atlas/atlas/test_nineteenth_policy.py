import unittest

import numpy as np

from atlas.nineteenth_policy import PRIMARY_MODEL, apply, groups
from whole.choice import HEADER, worst
from whole.path_mass import CHANNELS


class Nineteenth(unittest.TestCase):
    def setUp(self):
        self.rows = []
        for mid, prod, role in (("2", "1", "2"), ("1", "1", "0"), ("3", "0", "0"), ("u1", "1", "0")):
            row = ["", mid, "", prod, ""] + ["0"] * (len(HEADER) - 5)
            row[HEADER.index("all_role")] = role
            self.rows.append(row)
        self.credits = {k: {1: 11, 2: 22, 3: 33} for k in CHANNELS}
        self.base = np.ones(4)

    def test_move(self):
        scores = apply(self.rows, self.base, self.credits)
        self.assertEqual(len(scores), 5)
        for vector in scores.values():
            np.testing.assert_array_equal(worst(vector), [4, 1, 4, 4])
        self.assertIn(PRIMARY_MODEL, scores)

    def test_no_graph_evidence(self):
        scores = apply(self.rows, self.base, {k: {} for k in CHANNELS})
        np.testing.assert_array_equal(worst(scores[PRIMARY_MODEL]), [4] * 4)

    def test_invalid(self):
        for i, bad in ((0, "PROJECT-1"), (1, "01"), (1, "5"), (1, "u0"), (3, "2")):
            original = self.rows[0][i]
            self.rows[0][i] = bad
            with self.assertRaises(ValueError):
                apply(self.rows, self.base, self.credits)
            self.rows[0][i] = original
        with self.assertRaises(ValueError):
            apply(self.rows, self.base, self.credits | {"wide": {4: 2}})

    def test_groups(self):
        self.assertEqual(sum(v == "separate" for v in groups().values()), 28)
