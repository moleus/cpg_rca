import unittest

import numpy as np

from .recurrent_rank import UNIT, cohort, identity


def sample(ids, ranks, data):
    keys = list(range(len(ids)))
    index = {k: np.array(ids[k]) for k in keys}
    yes = {k: np.ones(len(ids[k]), dtype=bool) for k in keys}
    evidence = {k: np.array(data[k], dtype=bool) for k in keys}
    base = {k: np.array(ranks[k]) for k in keys}
    remote = {k: index[k] == 1 for k in keys}
    return list(cohort(index, evidence, base, yes, remote, dict(enumerate(keys))))


class RecurrentTest(unittest.TestCase):
    def test_identity(self):
        self.assertEqual(identity("p/C.java:1-2 m"), identity("p/C.java:6-9 m"))
        self.assertNotEqual(identity("p/C.java:1-2 m"), identity("q/C.java:1-2 m"))

    def test_holdout(self):
        ids = [[0, 0, 1, 2], [0, 0, 1, 3], [0, 3]]
        ranks = [[2, 2, 3, 4], [4, 1, 2, 3], [2, 1]]
        flags = [[1, 1, 1, 1], [1, 1, 0, 0], [0, 0]]
        _, (count, mean, paths, rare), orders = sample(ids, ranks, flags)[0]
        self.assertEqual(count.tolist(), [2, 2, 1, 0])
        self.assertEqual(mean.tolist(), [(UNIT // 11 + UNIT // 12) // 2] * 2 + [UNIT // 12, 0])
        self.assertEqual(paths.tolist(), [1, 1, 0, 0])
        self.assertEqual(rare.tolist(), [False, False, True, False])
        self.assertEqual(orders["penalty"][0], orders["penalty"][1])
        self.assertEqual(orders["remote_penalty"].argmax(), 2)
        ranks[0] = [1, 2, 4, 3]
        self.assertEqual(sample(ids, ranks, flags)[0][1][1].tolist(), mean.tolist())

    def test_singleton(self):
        _, (count, mean, paths, rare), orders = sample([[0, 1, 2]], [[2, 1, 3]], [[1, 0, 0]])[0]
        self.assertFalse(any(np.any(v) for v in (count, mean, paths, rare)))
        for result in orders.values():
            self.assertEqual(np.argsort(-result).tolist(), [1, 0, 2])

    def test_missing(self):
        with self.assertRaises(ValueError):
            sample([[0, 1]], [[1]], [[1, 0]])
