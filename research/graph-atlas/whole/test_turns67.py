import unittest

import numpy as np

from whole.turns67 import predict, route, shape, tree


def sample():
    parts = []
    for i, back, rel, d in ((1, 0, "null", -1), (2, 1, "caller", 1), (3, 2, "calls", 2),
                            (4, 3, "calls", 3), (5, 3, "caller", 3), (6, -1, "", -1)):
        if back >= 0:
            parts.append(f"P\t7\t{i}\t{back}\t{rel}\tmethod")
        parts.append("\t".join(["R", str(i), "name"] + ["0"]*6 + [str(int(i == 1))] +
                               ["-1", "0"]*7 + [str(d), str(i)]))
    return ("\n".join(parts)+"\n").encode()


class Directions(unittest.TestCase):
    def test_patterns(self):
        for s, group in (("", "none"), ("U", "direct"), ("DDD", "direct"), ("UDD", "siblings"),
                         ("DDUU", "shared"), ("DUDU", "multi")):
            self.assertEqual(shape(s), group)
        info = tree(sample(), 6, 5)
        self.assertEqual(route(info, 4), ([1, 2, 3, 4], "UDD"))
        self.assertEqual(route(info, 5), ([1, 2, 3, 5], "UDU"))
        self.assertEqual(route(info, 6), ([], ""))

    def test_invalid(self):
        with self.assertRaises(AssertionError):
            tree(sample(), 6, 4)
        with self.assertRaises(AssertionError):
            route(tree(sample().replace(b"4\t3\tcalls", b"4\t4\tcalls"), 6, 5), 4)

    def test_paths(self):
        info = tree(sample(), 6, 5)
        base = np.array([1, 2, 3, 4, 6, 6])
        attrs = np.array([[1]*6, [1, 0, 0, 0, 0, 0], [-1]*6])
        depth = np.array([[-1, 1, 2, 3, 3, 31], [-1]*6])
        orders, masks, _ = predict(base, attrs, depth, info)
        self.assertEqual(np.flatnonzero(masks["siblings"]).tolist(), [3])
        self.assertEqual(np.flatnonzero(masks["multi"]).tolist(), [4])
        self.assertEqual(orders["siblings"].tolist(), [2, 3, 4, 1, 6, 6])
        attrs[0, 1] = 0
        orders, masks, _ = predict(base, attrs, depth, info)
        self.assertFalse(any(v.any() for v in masks.values()))
        for v in orders.values():
            np.testing.assert_array_equal(v, base)
