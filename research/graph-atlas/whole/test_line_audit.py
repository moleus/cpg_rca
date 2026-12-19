import unittest

from line_audit import graph, hunks, locate, offsets, owner


class LocationTest(unittest.TestCase):
    def test_patch(self):
        old, attached = hunks(
            b"@@ -7,0 +8,9 @@ fn\n+body\n@@ -13 +23 @@\n@@ -15,3 +24,0 @@"
        )
        self.assertEqual(old, {13, 15, 16, 17})
        self.assertEqual(attached, {7})
        self.assertEqual(offsets({3, 5}, {4, 6}, 4), 2)
        self.assertEqual(offsets(set(), {4}, 4), 0)

    def test_innermost(self):
        spans = [(4, 10, "outer"), (5, 6, "inner")]
        self.assertEqual(owner(spans, 5), "inner")
        self.assertEqual(owner(spans, 4), "outer")
        self.assertIsNone(owner(spans + [(5, 6, "same")], 6))

    def test_deeper_overlap(self):
        key = "a/X.java:7-20 work"
        out = [
            "P\t1\t1\t0\troot\t1@a/X.java:9/read/a",
            "P\t1\t2\t1\tload\t2@a/X.java:10/read/b",
            "P\t1\t3\t2\tload\t3@a/X.java:11/write/b",
            "P\t1\t4\t2\tload\t4@a/X.java:12/static/b",
            "\t".join(["R", "1", key] + ["0"] * 9 + ["1", "2"]),
        ]
        evidence = graph(out, {key})
        r = locate(evidence, key, {11}, set())
        self.assertEqual(r["all_lines"], "10 11")
        self.assertTrue(r["all_overlap"])
        self.assertFalse(r["shortest_overlap"])
        r = locate(evidence, key, set(), {6})
        self.assertTrue(r["insert_only"])
        self.assertFalse(r["all_overlap"])
