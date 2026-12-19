import unittest

from ninth_replay import audit, fields, flags


class Replay(unittest.TestCase):
    def test_supply(self):
        tree = {
            1: (2, "argument", "123@X.java:33/read/MIN_VALUE"),
            2: (3, "store", "t"),
            3: (4, "load", "u"),
            4: (0, "null", "y"),
        }
        self.assertEqual(flags(1, tree), (1, 1, 1))
        self.assertEqual(flags(2, tree), (1, 0, 0))
        self.assertEqual(flags(3, tree), (0, 0, 0))
        self.assertEqual(flags(0, tree), (0, 0, 0))

    def test_tied_prior(self):
        index = {"prior_" + x: i + 5 for i, x in enumerate(fields)}
        rows = [
            ["K-1", "1", "X.java:2-2 f", "1", "0.1", 0, 3, 2, 3, 2, -1, -1, 1, 1, 1],
            ["K-1", "2", "X.java:3-3 g", "1", "0.1", 1, 3, -1, 3, -1, -1, -1, 1, 1, 1],
        ]
        ref = {
            "issue": "K-1",
            "pool": 2,
            "mapped": 1,
            "hard_pool": 1,
            "hard_targets": 1,
            "store": 1,
            "argument": 1,
            "literal": 1,
            "initialized": 2,
            "distance": 1,
            "stored": 1,
            "supplied": 1,
            "constant": 1,
            "combined": 1,
            "hard": 1,
            "values_targets": 1,
            "receiver_targets": 1,
            "deep_values_targets": 1,
            "deep_receiver_targets": 1,
            "raw_exact_targets": 0,
            "raw_methods_targets": 0,
        }
        audit(rows, index, {"X.java:2-2 f"}, ref, "prior")
        with self.assertRaises(AssertionError):
            audit(rows, index, {"X.java:2-2 f"}, dict(ref, combined=2), "prior")
