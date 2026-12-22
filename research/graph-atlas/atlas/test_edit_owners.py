import itertools
import unittest

from .edit_owners import file_labels, split_labels


class Ownership(unittest.TestCase):
    def test_wave(self):
        spans = {"ctor": (63, 108), "apply": (70, 106)}
        patch = "@@ -30 +30 @@\n@@ -80,18 +79,9 @@\n@@ -101,0 +94 @@\n"
        self.assertEqual(file_labels("nineteenth", spans, patch), (set(spans), {"ctor"}))
        self.assertEqual(file_labels("twentieth", spans, patch), ({"apply"}, {"ctor"}))

    def test_multiple_changes(self):
        spans = {"outer": (1, 200), "a": (50, 80), "b": (120, 130)}
        self.assertEqual(split_labels(spans, [(50, 1), (125, 0)]), ({"a", "b"}, {"outer"}))
        self.assertEqual(split_labels(spans, [(50, 1), (125, 0), (1, 2)]), (set(spans), set()))
        self.assertEqual(split_labels(spans, [(49, 3)]), ({"a", "outer"}, set()))
        self.assertEqual(split_labels(spans, [(80, 0)]), ({"outer"}, set()))

    def test_multilevel(self):
        spans = {"a": (1, 99), "b": (2, 20), "c": (5, 6), "d": (5, 6)}
        self.assertEqual(split_labels(spans, [(5, 0)]), ({"c", "d"}, {"a", "b"}))
        self.assertEqual(split_labels(spans, [(5, 0), (6, 0)]), ({"b", "c", "d"}, {"a"}))
        self.assertEqual(split_labels(spans, [(99, 0), (0, 0)]), (set(), set()))

    def test_exhaustive(self):
        ranges = list(itertools.combinations_with_replacement(range(1, 6), 2))
        for a, b in itertools.product(ranges, repeat=2):
            spans = {1: a, 2: b, 3: (1, 5)}
            for first, count in itertools.product(range(1, 7), range(7)):
                all_hits, own = set(), set()
                for line in range(first, first + max(1, count)):
                    hit = {k for k, (lo, hi) in spans.items() if lo <= line <= hi - (count == 0)}
                    all_hits |= hit
                    for k in hit:
                        lo, hi = spans[k]
                        if not any(lo <= spans[j][0] and spans[j][1] <= hi and spans[j] != spans[k] for j in hit):
                            own.add(k)
                self.assertEqual(split_labels(spans, [(first, count)]), (own, all_hits - own))

    def test_malformed(self):
        for hunk in [(-1, 1), (0, 2), (1, -3)]:
            with self.assertRaises(ValueError):
                split_labels({}, [hunk])
