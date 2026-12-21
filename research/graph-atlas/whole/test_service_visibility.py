import re
import unittest

from service_visibility import association, contrast, profiles
from stack_marker import transformed


class ServiceControls(unittest.TestCase):
    def test_silence(self):
        def row(key, target, total, post="2"):
            return dict(case=key, target=str(target), dataset="group", service="shop",
                        has_file="1", with_trace="1", pre="0", post=str(total),
                        total=str(total), spans_pre="10", spans_post=post)
        sample = [row("a", 1, 0), row("b", 0, 0), row("c", 0, 5), row("d", 0, 0, "0")]
        data = profiles(sample, 1)
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["elsewhere"], 2)
        self.assertEqual(data[0]["elsewhere_silent"], 1)
        self.assertEqual(association(data)["flagged_silent"], 0)
        self.assertEqual(profiles(sample, 3), [])

    def test_alignment(self):
        def group(n):
            return dict(dataset="x", elsewhere=4, elsewhere_silent=n, target=3,
                        target_silent=min(3, n))
        result = association([group(4), group(0), group(0)])
        self.assertEqual((result["tail"], result["assignments"]), (1, 3))

    def test_group_repeats(self):
        a = dict(case="a", dataset="x", scenario="s", logs="1", scope="1")
        b = dict(a, logs="0")
        result = contrast([(a, b), (a, b), (a, b)], "logs", "first")
        self.assertEqual((result["interaction"], result["p_two"]), (3, 1))

    def test_marker(self):
        frame = re.compile(r"^ +at ", re.M)
        row = (True, "shop", "header\n   at old.detail(Clone:4)\nsecond", 9)
        s, m, n = transformed(row, "marker", frame)
        self.assertTrue(frame.search(m))
        self.assertNotIn("old", m)
        self.assertEqual((s, n), ("shop", 9))
        self.assertEqual(transformed(row, "before_first", frame), row[1:])
        self.assertEqual(transformed(row, "after_first", frame), (s, "header", n))
        self.assertIsNone(transformed(row, "drop", frame))
