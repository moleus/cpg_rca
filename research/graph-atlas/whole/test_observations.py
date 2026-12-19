import unittest

from moved import update
from observations import features, issue, rank


class ObservationTests(unittest.TestCase):
    def test_move(self):
        old = {"anchors": ["m"], "stack": [], "lines": ["a", "b", "a"]}
        moved = update(old, {"b": "a"})
        self.assertEqual(moved["lines"], ["a", "a", "a"])
        self.assertEqual(old["lines"], ["a", "b", "a"])
        self.assertEqual(moved["anchors"], old["anchors"])
        with self.assertRaises(AssertionError):
            update(old, {"missing": "c"})

    def test_ties(self):
        self.assertEqual(rank([0, 0, 0], [0, 1]), 3)
        self.assertEqual(rank([], []), 0)

    def test_only_moved_rank_changes(self):
        idx = {name: 5 + i for i, name in enumerate(features)}
        rows = [
            ["k", str(i), str(i), "1", s] + ["-1"] * 4
            for i, s in enumerate(["0.12", "0.1"], 1)
        ]
        vec = {"2": (-1,) * 7 + (1,)}
        ranks = issue(rows, idx, vec, {"2"})
        self.assertTrue(all(r["top_rank"] == 2 for r in ranks[:-1]))
        self.assertEqual(ranks[-1]["top_rank"], 1)
        self.assertEqual(ranks[-1]["targets"], 1)
