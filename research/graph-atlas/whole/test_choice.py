import unittest
from unittest.mock import patch

import numpy as np
from scipy.optimize import check_grad

from choice import (
    HEADER,
    evaluate,
    fit,
    labels_for,
    matrix,
    objective,
    place,
    predict,
    separate,
    summary,
    worst,
)


def sample():
    blank = [0, -1, -1, -1, -1, -1, -1, 0, 0, 0]
    writer = [0, 4, 3, 4, 3, -1, 3, 1, 1, 0]
    root = [1, 0, 0, 0, 0, -1, 0, 0, 0, 0]
    return [
        ["X", "1", "m/Cache.java:5-8 putTask", 1, "", *blank, *writer],
        ["X", "2", "m/Log.java:1-3 readTask", 1, "0.5", *root, *root],
        ["X", "u1", "m/Cache.java:1-2 Cache", 1, "0.1", *blank, *blank],
    ]


class Choice(unittest.TestCase):
    def test_inventory(self):
        rows = sample()
        self.assertTrue(all(len(r) == len(HEADER) for r in rows))
        names, prior, x, columns, cut = matrix(rows)
        self.assertEqual(len(names), 3)
        self.assertEqual(columns[cut], "value")
        self.assertEqual(prior.tolist(), [0, 0.5, 0.1])
        for name in (
            "change",
            "supplier",
            "only_full",
            "off_stack_writer",
            "new_writer",
        ):
            self.assertEqual(x[:, columns.index(name)].tolist(), [1, 0, 0])
        self.assertEqual(x[2, columns.index("writer_file")], np.float32(np.log(2)))
        self.assertGreater(x[0, columns.index("method_terms")], 0)

    def test_permutation_and_identity(self):
        rows = sample()
        x = matrix(rows)[2]
        for i, row in enumerate(rows):
            row[:2] = ["OTHER", str(8 + i)]
        np.testing.assert_array_equal(x, matrix(rows[::-1])[2][::-1])

    def test_context_ablation(self):
        rows = sample()
        _, _, x, _, cut = matrix(rows)
        rows[0][16:] = [-1] * 6 + [0] * 3
        z = matrix(rows)[2]
        np.testing.assert_array_equal(x[:, :cut], z[:, :cut])
        self.assertFalse(np.array_equal(x, z))

    def test_ties_and_collisions(self):
        y = labels_for(["a", "a", "b", "c"], {"a", "c"})
        self.assertEqual(y.tolist(), [False, False, False, True])
        scores = np.array([1, 1, 2, 1])
        self.assertEqual(worst(scores).tolist(), [4, 4, 1, 4])
        self.assertEqual(place(scores, y), 4)
        self.assertEqual(place(scores, y & False), 0)

    def test_gradient_and_fit(self):
        names, prior, x, cols, _ = matrix(sample())
        data = [
            (x, labels_for(names, set(names[:2]))),
            (x, labels_for(names, {names[0]})),
        ]
        start = np.zeros(len(cols))
        error = check_grad(
            lambda b: objective(b, data)[0],
            lambda b: objective(b, data)[1],
            start,
        )
        self.assertLess(error, 1e-5)
        beta = fit(data, len(cols))
        self.assertLess(objective(beta, data)[0], objective(start, data)[0])
        out = predict(prior, x, {"flow": beta})
        self.assertEqual(len(out["flow"]), len(names))
        self.assertEqual(out["flow"].argmax(), 0)

    def test_disjoint(self):
        a = {"X": {"repo": "a"}}
        separate([a, {"Y": {"repo": "b"}}])
        for b in ({"Y": {"repo": "a"}}, {"X": {"repo": "b"}}):
            with self.assertRaises(ValueError):
                separate([a, b])

    def test_explanation(self):
        rows = sample()
        names, prior, x, columns, cut = matrix(rows)
        y = labels_for(names, {names[0]})
        ref = dict.fromkeys(
            "clean primary unique outside mapped distance stored supplied hard".split(),
            "1",
        )
        ref.update(issue="X", repo="abc", pool="3")
        models = {"context": np.zeros(cut), "flow": np.zeros(len(columns))}
        models["flow"][columns.index("supplier")] = 2
        data = [(ref, rows, prior, x, y, columns, cut)]
        with patch("choice.stream", return_value=data):
            reports, top = evaluate("twelfth", {}, columns, models)
        self.assertEqual(len(top), 9)
        self.assertEqual(reports[0]["context"], 3)
        self.assertEqual(reports[0]["flow"], 1)
        best = next(t for t in top if t["model"] == "flow" and t["rank"] == 1)
        self.assertEqual((best["score"], best["target"], best["supply"]), (2, 1, 1))

    def test_group_denominators(self):
        report = dict(
            repo="abc",
            initialized=6,
            distance=9,
            hard=0,
            context=12,
            flow=0,
            supplied=11,
            stored=14,
            clean="1",
            primary="1",
            unique="1",
            outside="0",
        )
        rows = list(summary([report, report | dict(initialized=20, flow=10)]))
        result = {r["group"]: r for r in rows if r["model"] == "flow"}
        r = result["primary"]
        self.assertEqual(
            (r["n"], r["need"], r["top10"], r["gains"], r["losses"]), (2, 2, 1, 1, 1)
        )
        self.assertEqual(result["outside"]["mrr30"], "")
