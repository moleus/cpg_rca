import unittest

import numpy as np

from whole.reach52 import predict


class ReachTest(unittest.TestCase):
    def run_case(self, d):
        r = np.array([1, 3, 3, 4, 5])
        return predict(np.asarray(d), {"registered": r, "distant": r})

    def test_isolated(self):
        _, orders = self.run_case([[-1] * 4, [-1] * 4])
        for x in orders.values():
            self.assertEqual(list(x), [1, 3, 3, 4, 5])

    def test_empty_tail(self):
        masks, orders = self.run_case([[1, -1, 4, 3], [1, -1, 24, 25]])
        self.assertEqual(list(masks["short"]), [True, False, True, False, False])
        self.assertEqual(list(orders["reachable"]), [1, 4, 2, 3, 5])
        self.assertEqual(list(orders["short"]), [1, 3, 2, 4, 5])
        self.assertEqual(list(orders["remote"]), [3, 4, 1, 2, 5])
        self.assertEqual(list(orders["near"]), [1, 3, 3, 4, 5])

    def test_shift_control(self):
        _, orders = self.run_case([[-1] * 4, [1, -1, -1, -1]])
        self.assertEqual(orders["rare"][0], 1)
        self.assertEqual(orders["shift"][2], 1)
        self.assertTrue(all(v[-1] == 5 for v in orders.values()))
