import unittest
from whole.language_check import read, OUTPUT
from whole.language_gaps import hint
from whole.language_inventory import extension
from whole.native_sources import cases


class GapsTest(unittest.TestCase):
    def test_examples(self):
        for path, expected in [(b"lib/x.inl", "C/C++ include candidate"),
                               (b"src/c.cs", "C#"), (b"a/File.java-tmpl", "Java template candidate"),
                               (b"x/foo.java.in", "template .java"),
                               (b"regress/test002", "extensionless test candidate"),
                               (b"tests/Makefile", "Make"), (b"src/ox.unknown", "unclassified")]:
            self.assertEqual(hint(path), expected)
        self.assertEqual(extension(b"a.py/name"), "(none)")

    def test_partitions(self):
        totals = read(OUTPUT / "gaps.csv")
        panel = read(OUTPUT / "gap-cases.csv")
        expected = {r["issue"]: r["other"] for r in cases("all")}
        self.assertEqual(len(panel), len(expected))
        self.assertEqual({r["issue"]: r["files"] for r in panel}, expected)
        for k in ("files", "test_paths", "regression", "either"):
            self.assertEqual(sum(int(r[k]) for r in totals), sum(int(r[k]) for r in panel))
        for row in panel + totals:
            test, reg, both, n = [int(row[k]) for k in ("test_paths", "regression", "either", "files")]
            self.assertLessEqual(max(test, reg), both)
            self.assertLessEqual(both, min(test + reg, n))
        self.assertEqual(sum(int(r["unclassified"]) for r in panel),
                         sum(int(r["files"]) for r in totals if r["hint"] == "unclassified"))


if __name__ == "__main__":
    unittest.main()
