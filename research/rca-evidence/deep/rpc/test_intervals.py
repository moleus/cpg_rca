import unittest
import numpy as np
from gate import gap, choose
from timing import union, within
from transfer import winner, sign


class Coverage(unittest.TestCase):
    def test_overlap(self):
        self.assertEqual(union([(0, 3), (2, 5), (3, 4), (5, 7), (8, 9), (10, 10)]), 8)
        self.assertEqual(union([]), 0)

    def test_link_filter(self):
        rows = [
            (0, 100, "GET /a", "trace", "server", None, True),
            (5, 40, "GET", "trace", "a", "server", True),
            (20, 40, "GET", "trace", "b", "server", True),
            (70, 20, "GET", "other", "c", "server", True),
            (95, 15, "POST", "trace", "d", "server", True),
        ]
        (_, a), counts = within(rows, 0, "s")
        self.assertEqual(a["linked"], 40)
        self.assertEqual(a["time"], 25)
        self.assertEqual(counts["children"], 4)
        self.assertEqual(counts["id_matches"], 3)

    def test_gaps_and_ties(self):
        self.assertEqual(gap(np.array([])), 90)
        self.assertEqual(gap(np.array([1.0, 46.0, 50.0])), 45)
        self.assertEqual(
            set(choose({"a": (44, 45), "b": (46, 45), "c": (5, 44)})), {"a"}
        )
        self.assertEqual(winner({"a": 1, "b": 1}, "a"), 2)
        self.assertEqual(winner({}, "a"), 0)

    def test_groups(self):
        one = dict(scenario="h", a=1, b=2)
        self.assertEqual(sign([one] * 3, "a", "b"), (1, 0, 1.0))
        self.assertEqual(
            sign([dict(one, scenario=i) for i in range(3)], "a", "b"), (3, 0, 0.25)
        )


if __name__ == "__main__":
    unittest.main()
