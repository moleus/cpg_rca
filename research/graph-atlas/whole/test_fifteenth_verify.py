"""Small full-list checks for the independent prediction reader."""

import unittest

import numpy as np
import transfer
from fifteenth_verify import ORDER, bound_row, hit, load_weights, reconstruct, worst


class FullRankChecks(unittest.TestCase):
    def test_cutoff(self):
        v = np.array([9, 8, 7, 6, 5, 4, 3, 2, 1, 0, 0, -1])
        self.assertEqual(list(worst(v)), [1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 11, 12])
        self.assertEqual([hit(x) for x in (0, 1, 10, 11)], [0, 1, 1, 0])

    def test_fixed_fits(self):
        rows = []
        for i in range(14):
            role = i % 4
            row = [
                "ID",
                str(i + 1),
                f"src/P{i % 3}.java:{i + 2}-{i + 4} setUserMap",
                str(int(i != 4)),
                str(i / 10) if i < 9 else "",
            ]
            vec = [
                role,
                i - 1,
                i - 1,
                i - 1,
                i - 1,
                i - 1,
                i - 1,
                int(i % 3 == 0),
                int(i % 3 == 0),
                0,
            ]
            rows.append(row + list(map(str, vec * 2)))
        signals = np.arange(70).reshape(14, 5).astype(float) % 6
        expected = transfer.predict(rows, signals, transfer.models("future"))
        actual = reconstruct(rows, signals, load_weights(False))
        self.assertEqual(set(actual), set(ORDER))
        for arm in ORDER:
            np.testing.assert_array_equal(expected[arm], actual[arm])
        self.assertEqual(actual["supplied"][4], actual["initialized"][4])
        self.assertEqual(actual["supplied"][12], 0.25)

    def test_unmapped_in_denominator(self):
        r = {
            "issue": "X",
            "repo": "p",
            "gold": "1",
            "mapped": "0",
            "outside": "1",
            "unique": "1",
            "fusion": "0",
            "initialized": "0",
        }
        a = bound_row(r, {"receiver_targets": "0", "deep_receiver_targets": "0"})
        self.assertEqual(
            (a["hit"], a["mapped_ceiling"], a["unmapped_possible"]), (0, 0, 1)
        )
        self.assertEqual(a["outside_prior_and_reach"], 1)
