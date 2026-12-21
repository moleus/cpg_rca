import unittest

import numpy as np
from whole import choice
from .sixteenth_predict import expanded, score


class LockedRanking(unittest.TestCase):
    def test_alarm_and_missing_inputs(self):
        clean = dict(logs=["warn"], frames=[], extra=[], headers=[])
        self.assertEqual(expanded(clean), ({}, {}))
        for field in ("fix", "gold", "label", "title", "file", "description", "edit"):
            with self.assertRaises(ValueError):
                expanded(dict(clean, **{field: "x"}))

    def test_boundary_and_ambiguous_names(self):
        values = np.array([3] * 9 + [1, 1, 0])
        base = dict(initialized=values, fusion=values)
        scores, mat, _ = score([()] * 12, base, {}, ({}, {}))
        self.assertFalse(mat.any())
        self.assertEqual(list(choice.worst(scores["registered"])), [9] * 9 + [11, 11, 12])
        self.assertEqual(choice.place(scores["registered"], values == 1), 11)
        labels = choice.labels_for(["a", "a", "b"], {"a"})
        self.assertEqual(choice.place(values[:3], labels), 0)

    def test_lexical_tier_never_uses_distance(self):
        views = expanded(dict(logs=[], headers=[], frames=[], extra=["invalid encoding name"]))
        rows = [["k", str(i), "File.java:1-1 read", "1"] for i in range(3)]
        rows[0][2] = "File.java:2-2 other"
        values = np.array([3., 1., 1.])
        base = dict(initialized=values, fusion=values)
        # Deliberately omit the path columns. A path-dependent implementation fails.
        out, mat, invalid = score(rows, base, {"File.java": b"defaultCharset()\nother()\n"}, views)
        self.assertEqual(invalid, 0)
        self.assertEqual(mat.any(axis=1).tolist(), [False, True, True])
        self.assertEqual(list(choice.worst(out["registered"])), [3, 2, 2])


if __name__ == "__main__":
    unittest.main()
