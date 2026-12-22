import unittest

import numpy as np

from whole.producers66 import key, predict, signals


class Producers(unittest.TestCase):
    def setUp(self):
        names = ("A getSession", "A setSession", "B setSession", "A readUserName",
                 "B writeUserName", "B readUserName", "A setUserName", "A addUserName",
                 "C readUserName", "B setUserName", "C setUserName", "C getSession")
        self.rows = [["", str(i+1), f"{n[0]}.java:4-6 {n[2:]}"] for i, n in enumerate(names)]
        self.depth = np.array([[-1, 3, 5, 6, 8, 3, 1, 4, 8, 6, 4], [-1, -1, -1, 4, -1, -1, -1, 6, -1, -1, -1]])
        self.attrs = np.array([[1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, -1],
                               [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, -1],
                               [*self.depth[1], -1], [-1]*12, [-1]*12])

    def test_scopes(self):
        masks = signals(self.rows, self.depth, self.attrs)
        for k, expected in (("producer", [1, 4]), ("file", [1]), ("other", [4]),
                            ("same", [5, 8]), ("root", [1])):
            self.assertEqual(np.flatnonzero(masks[k]).tolist(), expected, k)
        self.assertEqual(masks["shift"].sum(), 2)

    def test_line(self):
        self.attrs[2, 3] = -1
        self.depth[1, 3] = -1
        self.attrs[3, 3] = 2
        masks = signals(self.rows, self.depth, self.attrs)
        self.assertTrue(masks["other"][4])
        self.assertFalse(masks["same"][3])

    def test_no_evidence(self):
        self.attrs[1, :11] = 0
        self.attrs[2, :] = self.depth[1, :] = -1
        base = np.array([1, 3, 3, 4, 5, 6, 7, 8, 9, 10, 12, 12])
        for v in predict(base, signals(self.rows, self.depth, self.attrs)).values():
            np.testing.assert_array_equal(v, base)

    def test_rank(self):
        base = np.array([1, 3, 3, 4, 5, 6, 7, 8, 9, 10, 12, 12])
        masks = signals(self.rows, self.depth, self.attrs)
        v = predict(base, masks)["producer"]
        self.assertEqual(v[1], 1)
        self.assertEqual(v[4], 2)
        self.assertEqual(v[-2:].tolist(), [12, 12])

    def test_non_matches(self):
        for method in ("getURL", "getUrl4", "Session", "get", "A"):
            self.assertIsNone(key("A.java:4-6 " + method))
