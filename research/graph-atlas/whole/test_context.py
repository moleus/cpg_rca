"""Small checks of boundaries and position weighting."""

import unittest

from context_check import value
from context_lines import measure


class Context(unittest.TestCase):
    def test_middle(self):
        def match(lines):
            return 3 if "left" in lines else 0

        row = measure(["left", "err", "right"], [False, True, False], match)
        self.assertEqual(
            (row["error_pos"], row["left"], row["right"], row["three"]), (2, 3, 0, 3)
        )
        self.assertEqual(value(row, "uniform_other"), 0.5)
        self.assertEqual(value(row, "uniform_error"), 0)

    def test_boundary(self):
        for flags, first in [
            ([True, False], 1),
            ([False, True], 2),
            ([False, False], 0),
        ]:
            row = measure(["a", "b"], flags, lambda lines: 1 if lines else 0)
            self.assertEqual((row["left"], row["right"], row["three"]), (0, 0, 0))
            self.assertEqual(row["error_pos"], first)

    def test_duplicates(self):
        row = measure(
            ["e", "e", "b"],
            [True, True, False],
            lambda items: 10 if "e" in items else 11,
        )
        self.assertEqual(value(row, "uniform"), 2 / 3)
        self.assertEqual(value(row, "uniform_error"), 1)
        self.assertEqual(value(row, "uniform_other"), 0)

    def test_control_triples(self):
        def match(block):
            return 1 if "before" in block else 0

        row = measure(["before", "a", "err", "b", "z"], [0, 0, 1, 0, 0], match)
        self.assertEqual(value(row, "uniform_three"), 1 / 3)
        self.assertEqual(value(row, "three"), 0)
        self.assertEqual(value(row, "first_three"), 1)
        self.assertEqual(value(row, "last_three"), 0)
