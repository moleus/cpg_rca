import unittest

import numpy as np

from atlas.distant_fit import FITS, NAMES, STRUCTURE, adjust, describe, fit, statistics
from atlas.distant_transfer import ARMS, predict, prioritize, summarize
from whole.path_mass import worst
from whole.routes_extract import sha


def row(i, file, receiver, store=0, role=0):
    return ["", str(i), file + ".java:1-3 work", "1", ""] + ["0"] * 10 + [
        str(v) for v in (role, 0, -1, 0, receiver, 0, 0, store, 0, 0)]


class DistantFit(unittest.TestCase):
    def setUp(self):
        self.rows = [row(1, "A", 2, role=1), row(2, "A", -1, 1),
                     row(3, "B", 2, 1), row(4, "C", -1), row("u1", "C", -1)]
        self.distance = np.array([[1, -1, 3, 5], [2, -1, 2, -1]])
        self.x = describe(self.rows, self.distance)
        self.remote = np.array([4, 1, 2, 4, 5])

    def test_scopes(self):
        def field(name):
            return self.x[:, NAMES.index(name)].tolist()

        self.assertEqual(field("data_only"), [0] * 5)
        self.assertEqual(field("far_peer_receiver"), [0, 1, 0, 0, 0])
        self.assertEqual(field("routed_peer"), [0, 1, 0, 0, 0])
        self.assertEqual(field("earlier_than_call"), [0, 0, 1, 0, 0])
        self.assertEqual(field("far_received_writer"), [0, 0, 1, 0, 0])
        self.assertEqual(field("disconnected"), [0, 1, 0, 0, 0])
        self.assertEqual(field("mapped"), [1, 1, 1, 1, 0])
        self.assertEqual(field("root_peer"), [0, 1, 0, 0, 0])
        self.distance[0, 2] = -1
        self.x = describe(self.rows, self.distance)
        self.assertEqual(field("data_only"), [0, 0, 1, 0, 0])

    def test_exclusion(self):
        def sample(repo, group, targets):
            return statistics(repo, group, self.x, self.remote, targets)

        stats = {"a": sample("A", True, [1]), "b": sample("A", False, [2]),
                 "c": sample("B", True, [3, 4]), "d": sample("C", False, [1])}
        changed = dict(stats, a=sample("A", False, [4]), b=sample("A", True, [0]))
        for arm in FITS:
            ids, weights = fit(stats, "A", arm)
            self.assertEqual(ids, ["c", "d"] if arm == "all_reports" else ["c"])
            np.testing.assert_array_equal(weights, fit(changed, "A", arm)[1])
            self.assertTrue(np.any(weights))
            if arm == "flow":
                self.assertFalse(weights[:len(STRUCTURE)].any())
            if arm == "structure":
                self.assertFalse(weights[len(STRUCTURE):].any())
        self.assertFalse(np.array_equal(fit(stats, "A", "difficult")[1], fit(stats, "A", "placebo")[1]))
        with self.assertRaises(ValueError):
            fit({"a": stats["a"]}, "A", "flow")

    def test_invalid_or_tied(self):
        beta = np.zeros(len(NAMES))
        np.testing.assert_array_equal(worst(adjust(self.x, self.remote, beta)), self.remote)
        for targets in ([], [-1], [1, 1], [1, 5], [2.5]):
            with self.assertRaises(ValueError):
                statistics("A", True, self.x, self.remote, targets)
        with self.assertRaises(ValueError):
            adjust(self.x, np.array([3, 1, 2, 3, 5]), beta)
        with self.assertRaises(ValueError):
            describe(self.rows, self.distance + 1)
        with self.assertRaises(ValueError):
            describe([], np.zeros((2, 0)))

    def test_external(self):
        baseline = np.array([4, 1, 2, 4, 5])
        registered = {"registered": baseline, "distant": np.array([4, 1, 2, 3, 5])}
        weights = {arm: np.zeros(len(NAMES)) for arm in FITS}
        self.rows[-1][3] = "0"
        orders, found = predict(self.rows, registered, self.distance, weights, {sha(b"C.java")})
        self.assertEqual(tuple(orders), ARMS)
        self.assertEqual(found.tolist(), [False, False, False, True, False])
        self.assertEqual(orders["type_registered"].tolist(), [4, 2, 3, 1, 5])
        np.testing.assert_array_equal(orders["flow"], registered["distant"])
        np.testing.assert_array_equal(prioritize(baseline, np.zeros(5, bool)), baseline)
        with self.assertRaises(ValueError):
            prioritize(baseline, np.zeros(4, bool))
        sample = {"repo": "A", "separate": 1, "primary_difficult": 0, "rootless": 1, "promoted": 0}
        scores = list(summarize([{**sample, **dict.fromkeys(ARMS, 0)}]))
        self.assertTrue(all(not r["top10"] for r in scores))
        self.assertTrue(all(r["n"] == 0 for r in scores if r["group"] == "primary_difficult"))


if __name__ == "__main__":
    unittest.main()
