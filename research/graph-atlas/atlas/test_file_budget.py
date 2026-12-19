import unittest

import numpy as np

from .file_budget import manifests, order, variants
from .report import by_key
from .transfer import rank


class Budget(unittest.TestCase):
    def test_strictly_better(self):
        names = ["a/A.java:1-1 a", "a/A.java:2-2 b", "a/A.java:3-3 c",
                 "b/A.java:2-2 b", "Z.java:1-1 z"]
        v = np.array([4.0, 3.0, 3.0, 2.5, 2.5])
        ranks, extra = order(names, v, {"Z.java"})
        self.assertEqual(extra, ["a/A.java", "b/A.java"])
        self.assertEqual(tuple(ranks), variants)
        np.testing.assert_array_equal(ranks["initialized"], v)
        np.testing.assert_allclose(ranks["spread"], [4, 2.4, 2.4, 2.5, 2.5])
        np.testing.assert_allclose(ranks["support"], [4.6, 3.8, 3.8, 2.5, 2.5])
        labels = np.array([False, True, False, False, False])
        self.assertEqual(rank(ranks["initialized"], labels), 3)
        self.assertEqual(rank(ranks["one_per_file"], labels), 5)

    def test_ties_and_empty(self):
        for size in (0, 11):
            names = [f"A.java:{i}-{i} a" for i in range(size)]
            ranks, extra = order(names, np.zeros(size), set())
            self.assertEqual(extra, ["A.java"] if size else [])
            for values in ranks.values():
                self.assertEqual(rank(values, np.arange(size) == 0), size)

    def test_inputs(self):
        files = manifests("receiver-files.tsv")
        self.assertEqual(files.keys(), by_key("through-seven").keys())
        self.assertEqual(sum(map(len, files.values())), 5289)
        fresh = manifests("eighth-files.tsv")
        self.assertEqual(sum(map(len, fresh.values())), 2231)
        self.assertFalse(fresh.keys() & files.keys())
