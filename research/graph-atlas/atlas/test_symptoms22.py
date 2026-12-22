import unittest

import numpy as np

from atlas.symptoms22 import ARMS, predict, rank
from whole.choice import worst


class TestSymptoms(unittest.TestCase):
    def test_exploratory_orders(self):
        base = np.arange(1, 6)
        marks = np.array([0, 2, 2, 4, 0], dtype=np.int8)
        out = rank(base, marks, np.roll(marks, 2))
        self.assertEqual(tuple(out), ARMS)
        np.testing.assert_array_equal(-out["common"], [480, 84, 96, 27, 800])
        np.testing.assert_array_equal(-out["specific"], [30, 21, 24, 9, 50])
        np.testing.assert_array_equal(-out["commonShift"], [18, 560, 640, 108, 120])
        with self.assertRaises(ValueError):
            rank(base, marks, np.ones_like(marks))

    def test_no_trigger(self):
        base = np.array([2, 2, 3])
        marks = np.zeros(3, dtype=np.int8)
        for scores in rank(base, marks, marks).values():
            np.testing.assert_array_equal(worst(scores), base)

    def test_observation_channels(self):
        rows = [["", str(i), f"A.java:{i}-{i} f", "1", *(["0"] * 21)] for i in range(1, 4)]
        rows[1][3] = "0"
        rows[2][1] = "u1"
        files = {"A.java": b"int compare(Object a, Object b) { return a.x - b.x; }\rint x;"}
        symptom = "comparison method violates its general contract"
        record = {"logs": [], "headers": [], "frames": [symptom], "extra": [symptom]}
        base = np.array([3, 1, 2])
        _, stats = predict(rows, files, record, base, 2)
        self.assertEqual(stats[:4], (0, 0, 0, 0))
        record["headers"].append(symptom)
        orders, stats = predict(rows, files, record, base, 2)
        self.assertEqual(stats[:4], (1, 1, 1, 0))
        self.assertEqual(worst(orders["common"])[0], 1)
        rows[0][0] = "unexpected"
        with self.assertRaises(ValueError):
            predict(rows, files, record, base, 2)
