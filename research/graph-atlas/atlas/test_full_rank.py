import gzip
import json
import sys
import tempfile
import unittest
from pathlib import Path
import numpy as np
from .full_rank import historical_inputs, matrix, targets, worst, predict, prior_keys
from .ninth_score import details, summary


class RankTests(unittest.TestCase):
    def test_ties_and_collisions(self):
        np.testing.assert_array_equal(worst(np.array([2, 0, 2, 0, 1])), [2, 5, 2, 5, 3])
        self.assertEqual(
            targets(["a", "a", "b"], {"a", "b"}).tolist(), [False, False, True]
        )

    def test_no_truth_in_scoring(self):
        class Model:
            @staticmethod
            def decision_function(x):
                return x.sum(axis=1)

        k, _, path, build, base, gold = next(historical_inputs("new"))
        names, b, x, cut = matrix(path, build, base)
        models = [Model(), Model()]
        original = predict(models, x, cut, b)
        y = targets(names, gold)
        self.assertEqual(int(worst(b)[y].min()), int(prior_keys[k]["initialized"]))
        gold.clear()
        self.assertFalse(targets(names, gold).any())
        for name, vector in predict(models, x, cut, b).items():
            np.testing.assert_array_equal(original[name], vector)

    def test_union(self):
        seen = set()
        for k, _, path, build, base, gold in historical_inputs("new"):
            names, b, _, _ = matrix(path, build, base)
            y = targets(names, gold)
            self.assertEqual(len(names), int(prior_keys[k]["pool"]))
            self.assertEqual(y.sum(), int(prior_keys[k]["mapped"]))
            self.assertEqual(int(worst(b)[y].min()), int(prior_keys[k]["initialized"]))
            seen.add(k)
        self.assertEqual(seen, prior_keys.keys())

    def test_unbounded(self):
        target = "a.java:7-8 fill"
        stats = {"methods": 1, "parsed": 1, "digest": "a" * 64}
        cols = "deep_values deep_receiver deep_bothcall raw_exact raw_methods prod_walk".split()
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "fake.gz"
            with gzip.open(path, "wt") as f:
                for row in [
                    ["F", "a.java"],
                    ["R", 1, target, 4, 2, 0, 0, 0, 0, 0, *([-1, 0] * 8)],
                    ["Z", 0, *cols],
                    ["Z", 1, 30, 30, 3, -1, -1, -1],
                    ["S", "methods", 1],
                    ["D", stats["digest"]],
                ]:
                    print(*row, sep="\t", file=f)
            result = details(path, stats, {target: 1}, {target})
            self.assertEqual(
                (
                    result["deep_receiver_targets"],
                    result["receiver_targets"],
                    result["hard"],
                ),
                (1, 0, 0),
            )

    def test_missing_build(self):
        case = dict(
            repo="a",
            built=0,
            primary=1,
            unique=1,
            outside=1,
            clean=1,
            initialized=0,
            distance=0,
            stored=0,
            supplied=0,
            constant=0,
            combined=0,
            hard=0,
        )
        rows = list(summary([case, case | dict(built=1, initialized=1)]))
        (r,) = [
            a for a in rows if a["group"] == "primary" and a["variant"] == "combined"
        ]
        self.assertEqual(
            (r["reports"], r["built"], r["hits"], r["losses"], r["need"]),
            (2, 1, 0, 1, 2),
        )
        json.dumps(rows)


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
