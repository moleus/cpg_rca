import unittest

import numpy as np

from atlas.distance_rank import ARMS, score
from atlas.distance_replay import recover
from atlas.graph_ties import PROFILES, contrast, multiplicity, signatures
from whole.path_mass import worst


class DistanceTest(unittest.TestCase):
    def setUp(self):
        self.base = np.arange(1, 13)
        self.eligible = self.base != 2
        self.depth = np.array([1, 5, 2, 3, 3, 3, 4, 5, -1, 4, 1, -1])
        self.data = self.base == 10
        self.store = self.base >= 10
        self.supply = self.base == 12

    def scores(self):
        return score(self.base, self.eligible, self.depth, self.data, self.store, self.supply, seed=2)

    def test_orders(self):
        results = self.scores()
        self.assertEqual(tuple(results), ARMS)
        for k, v in results.items():
            np.testing.assert_array_equal(v, self.scores()[k])
            np.testing.assert_array_equal(np.sort(worst(v)), self.base)
        first = {
            "eligible": [1, 3, 4],
            "remote": [4, 5, 6, 7, 8, 9, 10, 12, 1, 2],
            "connected": [4, 5, 6, 7, 8, 10, 1],
            "unreached": [9, 12, 1],
            "protected": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12],
            "layers": [4, 7, 8, 9, 5, 10, 12, 6, 1],
            "data_first": [10, 4, 5],
            "writer": [10, 12, 4],
            "argument": [12, 4, 5],
        }
        for arm, expected in first.items():
            actual = 1 + np.argsort(-results[arm])[:len(expected)]
            np.testing.assert_array_equal(actual, expected, err_msg=arm)
        # Independently permute the eligible IDs, then apply their membership
        # to the eligible positions. Tier two retains baseline order.
        ids = np.flatnonzero(self.eligible)
        perm = np.random.default_rng(2).permutation(ids)
        preferred = set(ids[np.isin(perm + 1, first["remote"][:8])])
        self.assertEqual(len(preferred), 8)
        self.assertNotIn(1, preferred)
        expected = sorted(range(len(self.base)), key=lambda i: (i not in preferred, self.base[i]))
        np.testing.assert_array_equal(np.argsort(-results["shuffled"]), expected)

    def test_ties_and_empty_groups(self):
        self.eligible[:] = False
        self.base[-3:] = 12
        for v in self.scores().values():
            np.testing.assert_array_equal(worst(v), self.base)

    def test_invalid_priorities(self):
        self.base[0] = 3
        with self.assertRaises(ValueError):
            self.scores()
        self.base[0] = 1
        self.depth[5] = 0
        with self.assertRaises(ValueError):
            self.scores()
        self.depth[5] = 1
        self.store[:] = False
        with self.assertRaises(ValueError):
            self.scores()

    def test_graph(self):
        head = b"R\t1\tx\nR\t2\ty\nZ\t0\tdeep_receiver\textra\tdeep_bothcall\n"
        row = b"Z\t2\t4\t1\t3\n"
        np.testing.assert_array_equal(recover(head + row, 2), [[-1, 3], [-1, 4]])
        for bad in (head + row * 2, head + row[:-3], head + row.replace(b"\t3", b"\t0"),
                    head + row.replace(b"\t2", b"\t3"), head[6:] + row, row, head * 2):
            with self.assertRaises(AssertionError):
                recover(bad, 2)

    def test_feature_collisions(self):
        rows = [["issue", str(i+1), f"{'B' if i == 5 else 'A'}.java:{i+1}-{i+2} m{i}", "1", ""]
                + ["0"] * 20 for i in range(6)]
        rows[0][16] = "2"
        rows[1][22] = "1"
        rows[2][6] = "3"
        rows[3][2] = "A.java:4-6 alternate"
        base = {"registered": np.ones(6, dtype=int)*6, "initialized": np.arange(1, 7)}
        counts = signatures(rows, np.full(6, -1), base)
        self.assertEqual(len(PROFILES), 8)
        np.testing.assert_array_equal(counts[:, -1], [6, 5, 4, 3, 2, 1, 3, 1])
        order = np.array([3, 5, 1, 0, 4, 2])
        permuted = signatures([rows[j] for j in order], np.full(6, -1), {k: v[order] for k, v in base.items()})
        np.testing.assert_array_equal(counts[:, order], permuted)
        np.testing.assert_array_equal(multiplicity([[0, -1], [-1, 0], [0, -1]]), [2, 1, 2])

    def test_collision_penalty(self):
        base = np.array([2, 2, 3, 4])
        sizes = np.array([1, 2, 2, 1])
        mask = np.array([True, True, True, False])
        depth = np.array([1, 3, 3, -1])
        data = np.array([False, True, True, True])
        variants = contrast(base, sizes, mask, depth, data)
        np.testing.assert_array_equal(worst(variants["distinct"]), [1, 2, 3, 4])
        for name in ("distinct_data", "distinct_remote"):
            np.testing.assert_array_equal(worst(variants[name]), [2, 1, 3, 4])
        with self.assertRaises(ValueError):
            contrast(base, sizes * 0, mask, depth, data)
