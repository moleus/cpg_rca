import unittest

import numpy as np

from whole.branches72 import competition, mix, predict, route_ranks
from whole.test_turns67 import sample
from whole.turns67 import tree


class Branches(unittest.TestCase):
    def setUp(self):
        self.info = tree(sample(), 6, 5)
        self.base = np.arange(1, 8)
        self.attrs = np.array([[1]*6+[-1], [1]+[0]*5+[-1], [-1]*7])
        self.deep = np.array([self.info[3][1:], [-1]*6])

    def test_pivot(self):
        costs = competition(self.info, self.attrs[0, :6])
        self.assertEqual(costs, {1:(1, 0), 2:(1, 0), 3:(1, 0), 4:(2, 0), 5:(2, 1)})
        orders, ranks = predict(self.base, self.attrs, self.deep, self.info)
        np.testing.assert_array_equal(ranks["branch"], [0, 0, 0, 1, 2, 0, 0])
        np.testing.assert_array_equal(ranks["plain"], [0, 0, 0, 2, 2, 0, 0])
        np.testing.assert_array_equal(ranks["rotated"], [0, 0, 0, 0, 1, 2, 0])
        self.assertEqual(orders["branch"][-1], 7)
        self.assertEqual(orders["branch"][3], 2)

    def test_non_production_middle(self):
        self.attrs[0, 2] = 0
        orders, ranks = predict(self.base, self.attrs, self.deep, self.info)
        self.assertFalse(ranks["branch"].any())
        for order in orders.values():
            np.testing.assert_array_equal(order, self.base)

    def test_data_link_keeps_prior(self):
        self.attrs[2, 3] = 60
        self.deep[1, 3] = 60
        _, ranks = predict(self.base, self.attrs, self.deep, self.info)
        np.testing.assert_array_equal(ranks["branch"], [0, 0, 0, 0, 1, 0, 0])

    def test_ties_and_large_cost(self):
        rank = route_ranks(4, {0:2**102, 1:2**101, 2:2**101})
        np.testing.assert_array_equal(rank, [3, 2, 2, 0])
        np.testing.assert_array_equal(mix(np.arange(1, 5), np.array([0, 0, 0, 2])), [1, 2, 4, 4])

    def test_invalid_depth(self):
        self.info[3][5] = 4
        with self.assertRaises(AssertionError):
            competition(self.info, self.attrs[0, :6])
