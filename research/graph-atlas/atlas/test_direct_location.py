import unittest

import numpy as np

from .direct_location import assign, locations, promote


class TestLocation(unittest.TestCase):
    def test_channels(self):
        logs = [
            "[ERROR] /some/pkg/Filter.java:[59,68] failure",
            r"C:\src\Filter.java:[59,68]",
            "at p.File.m(File.java:32)",
            "ignore File.java:0",
        ]
        headers = ["CompileException: Parser.java:17: symbol missing"]
        frame = "p.Q.f(Q.java:1)"
        self.assertEqual(
            locations([logs, headers, [frame]]),
            {("Filter.java", 59), ("Parser.java", 17)},
        )

    def test_ambiguity(self):
        rows = [
            ["k", "1", "x/F.java:5-10 run"],
            ["k", "2", "y/F.java:10-19 parse"],
            ["k", "u1", "z/F.java:6-9 parse"],
        ]
        selected, *counts = assign(rows, {("F.java", n) for n in (1, 5, 6, 10)})
        self.assertEqual(counts, [2, 1, 1])
        self.assertEqual(selected.tolist(), [True, False, False])

    def test_all_methods_and_pessimistic_ties(self):
        prior = np.array([4.0, 0.1, 0.1, 1.0, 2.0])
        mask = np.array([False, True, True, False, True])
        self.assertEqual(promote(prior, mask).tolist(), [-1, 0, 0, -3, 3])
