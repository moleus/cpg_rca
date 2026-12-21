import unittest

import numpy as np
from body_rank import features
from body_signal import observe, projection, row_hash, symbols


class SourceTest(unittest.TestCase):
    def setUp(self):
        self.rows = [
            ["A-1", "1", "A.java:1-1 read"],
            ["A-1", "2", "A.java:2-2 initialize"],
            ["A-1", "3", "A.java:3-3 idle"],
            ["A-1", "u1", "Old.java:1-2 stale"],
        ]
        self.files = {
            "A.java": (
                b"return groupPlans.get(id);\r\n"
                b"groupPlans.put(node, value);\r\n"
                b"return 1;"
            )
        }

    def test_select_lines(self):
        text = (
            "groupPlans narrative\nERROR: sample\nCaused by: a.BadException: reason\n"
            "Suppressed: java.lang.Exception: wrong\n at i.A.read(A.java:1)"
        )
        log, headers, frames = observe([text])[0]
        self.assertEqual(log, ["ERROR: sample"])
        self.assertEqual(headers, ["Caused by: a.BadException: reason"])
        self.assertEqual(frames, ["i.A.read(A.java:1)"])
        self.assertIn("group plans", symbols("getGroupPlans"))

    def test_scoring_independent_of_label_order(self):
        rows = [r + ["1", ""] + ["0"] * 11 for r in self.rows]
        rows[0][15] = "2"
        rows[2][3] = "0"
        prior = np.array([3.0, 0.0, 1.0, 0.0])
        values = np.ones((4, 5))
        values[3] = 0
        columns, matrix = features(rows, prior, values)
        i = columns.index("point_producer")
        self.assertAlmostEqual(matrix[1, i], 1 / 1.3)
        self.assertFalse(matrix[[0, 2, 3], i].any())
        self.assertEqual(matrix[1, 0], matrix[3, 0])
        values[0, 0] = np.nan
        with self.assertRaises(ValueError):
            features(rows, prior, values)

    def test_later_read(self):
        query = [[], [], ["i.A.read(A.java:1)"]]
        _, values, counts = projection(self.files, self.rows, query)
        self.assertEqual(counts["point_lines"], 1)
        self.assertEqual(counts["without_declaration"], 1)
        self.assertEqual(counts["bad_span"], 0)
        self.assertGreater(values[1, 3], 0)
        self.assertGreater(values[1, 4], 0)
        self.assertEqual(values[0, 4], 0)
        self.assertFalse(values[2:].any())
        order = [2, 0, 3, 1]
        rows = [self.rows[i] for i in order]
        _, permuted, _ = projection(self.files, rows, query)
        np.testing.assert_array_equal(values[order], permuted)
        self.assertNotEqual(row_hash(self.rows), row_hash(rows))

    def test_ambiguous_stale_or_missing(self):
        rows = self.rows + [["A-1", "4", "other/A.java:1-1 read"]]
        files = {**self.files, "other/A.java": b"return plan;"}
        for frames in ([], ["i.A.read(A.java:1)"], ["i.A.read(A.java:2)"]):
            _, values, counts = projection(files, rows, [[], [], frames])
            self.assertEqual(counts["point_lines"], 0)
            self.assertFalse(values[:, 3].any())
        rows.append(["A-1", "5", "A.java:7-8 gone"])
        _, _, counts = projection(files, rows, [[], [], []])
        self.assertEqual(counts["bad_span"], 1)


if __name__ == "__main__":
    unittest.main()
