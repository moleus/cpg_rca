import unittest

from fifteenth_lines import old_lines, measure


class Locations(unittest.TestCase):
    def test_ranges(self):
        diff = b"@@ -7 +6,0 @@\n@@ -13,5 +12,3 @@\n@@ -19,0 +18,2 @@\n"
        self.assertEqual(old_lines(diff, 7, 15), ({7, 13, 14, 15}, set()))
        self.assertEqual(old_lines(diff, 20, 25), (set(), {19}))

    def test_start(self):
        row = dict(issue="X-1", view="all", mode="values", primary="1",
                   method="src/X.java:7-20 method", matches="1", steps="1",
                   points="12@src/X.java:10/read/x | 13@src/X.java:11/write/y")
        record = measure(row, b"@@ -11 +11 @@\n@@ -9,0 +9,2 @@\n")
        self.assertEqual((record["intersects"], record["distance"], record["by_insertion"]),
                         (0, 1, 1))
        row.update(steps="-1", points="")
        self.assertIsNone(measure(row, b"@@ -11 +11 @@\n")["start"])
