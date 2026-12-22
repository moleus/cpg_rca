import unittest

import numpy as np

from whole.anchors60 import HEADER, extract, predict


class TestAnchors(unittest.TestCase):
    def setUp(self):
        self.depth = np.array([[-1, 3, 5, 6, 1, 4, 7], [-1, -1, 9, -1, -1, -1, -1]])
        self.attrs = np.array([[1, 1, 1, 1, 1, 0, 1, -1], [0, 0, 0, 2, 0, 0, 0, -1],
                               [-1, -1, 9, -1, -1, -1, -1, -1], [2, -1, 4, 2, 2, 2, -1, -1],
                               [-1, 21, 2, 3, 3, 3, -1, -1]])
        self.base = np.array([3, 3, 1, 6, 6, 6, 7, 8])

    def test_routes(self):
        orders, masks = predict(self.base, self.depth, self.attrs)
        for key, wanted in (("exact", [0]), ("contrast", [0]), ("broad", [1]), ("repeat", [2]),
                            ("bridge", [0, 1]), ("shift", [2, 6])):
            self.assertEqual(np.flatnonzero(masks[key]).tolist(), wanted)
        self.assertEqual(orders["bridge"].tolist(), [2, 2, 3, 6, 6, 6, 7, 8])

    def test_empty(self):
        self.attrs[3:] = -1
        orders, masks = predict(self.base, self.depth, self.attrs)
        self.assertFalse(any(m.any() for m in masks.values()))
        for v in orders.values():
            np.testing.assert_array_equal(v, self.base)

    def test_alignment(self):
        rows = [[""] * len(HEADER) for _ in self.base]
        for i, row in enumerate(rows):
            row[1] = str(i+1) if i < 7 else "u1"
            for j, field in enumerate(("production", "all_role", "all_deep_receiver",
                                       "all_raw_exact", "all_raw_methods")):
                row[HEADER.index(field)] = str(self.attrs[j, i])
        np.testing.assert_array_equal(extract(rows, self.depth), self.attrs)
        rows[1][1] = "1"
        with self.assertRaises(AssertionError):
            extract(rows, self.depth)
