import unittest
from unittest.mock import patch
from . import report


class ReplayTests(unittest.TestCase):
    def test_threshold(self):
        for rank, expected in [(0, False), (1, True), (10, True), (11, False)]:
            self.assertEqual(report.hit({"rank": rank}, "rank"), expected)

    def test_damaged_checkpoint(self):
        source = report.by_key
        for table, field in [
            ("zookeeper", "retained"),
            ("zookeeper-boundaries", "javac"),
            ("zookeeper-paths", "compatible"),
            ("zookeeper-typed", "mapped"),
        ]:

            def damaged(name):
                rows = source(name)
                if name == table:
                    row = next(iter(rows.values()))
                    row[field] = str(int(row[field]) + 1)
                return rows

            with (
                self.subTest(table=table),
                patch.object(report, "by_key", damaged),
                self.assertRaises(AssertionError),
            ):
                report.project("zookeeper", 62)

    def test_transfer(self):
        for p, n, h in [("zookeeper", 62, 30), ("flink", 301, 77)]:
            rows, stages = report.project(p, n)
            self.assertEqual(stages["success"], h)
            self.assertEqual(report.summarize(p, rows)["blend"], h)


if __name__ == "__main__":
    unittest.main()
