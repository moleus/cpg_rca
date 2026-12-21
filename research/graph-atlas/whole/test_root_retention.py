import unittest

from root_retention import classify, compare, endpoint


class Retention(unittest.TestCase):
    def test_endpoints(self):
        self.assertEqual([endpoint("distance", v) for v in (0, 1, 10, 11)], [0, 1, 1, 0])
        self.assertEqual([endpoint("values_targets", v) for v in (0, 1, 11)], [0, 1, 1])

    def test_classes(self):
        self.assertEqual([classify(a, b) for a, b in [(1, 2), (0, 2), (2, 0), (0, 0)]],
                         ["both", "stack", "log", "neither"])

    def test_cancel(self):
        def pair(a, b):
            return dict(repo="a", extra_log=2, extra_stack=0,
                        supplied_before=a, supplied_after=b)
        result = compare("synthetic", "all", [pair(1, 0), pair(0, 10), pair(40, 30)], "supplied")
        self.assertEqual((result["gain"], result["loss"], result["raw_changed"]), (1, 1, 3))
        self.assertEqual(result["p_project"], 1)
