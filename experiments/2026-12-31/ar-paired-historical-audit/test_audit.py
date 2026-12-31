"""Regression tests. The optional training stack and historical jobs are never run."""
import ast
import hashlib
import itertools
import subprocess
import unittest

import numpy as np
from scipy import stats

import audit


def original_paired():
    """Load only the pure paired estimator from the checked source, without training imports."""
    raw = subprocess.check_output(["git", "-C", str(audit.HERE), "show",
                                   audit.PIN + ":research/scale/evaluate.py"])
    audit.require(hashlib.sha256(raw).hexdigest() ==
                  "c057f15c695cdf08f754cca72f01934d566d4e0cb27eaa00b36a500895974e50",
                  "Unrecognized evaluate.py")
    tree = ast.parse(raw)
    tree.body = [f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name == "paired"]
    ns = {"np": np, "stats": stats}
    exec(compile(tree, "evaluate.py", "exec"), ns)
    return ns["paired"]


class Recount(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = audit.read_inputs()
        cls.projects, cls.ranks, cls.scopes = audit.unpack(cls.data)
        cls.tables = audit.audit(cls.projects, cls.ranks, cls.scopes)
        cls.rows = {(r["scope"], r["base"], r["other"]): r for r in cls.tables["pairs.csv"]}

    def test_pinned_estimator(self):
        reference = original_paired()
        scores = {v: {k: rank or 10**6 for k, rank in r.items()} for v, r in self.ranks.items()}
        for (group, a, b), row in self.rows.items():
            with self.subTest(group=group, base=a, other=b):
                old = reference(scores[b], scores[a], sorted(self.scopes[group]), self.projects)
                for k, label in [("win", "wins"), ("loss", "losses"), ("n", "n"),
                                 ("a", "other_hits"), ("b", "base_hits"), ("p", "paired_p")]:
                    self.assertAlmostEqual(old[k], row[label], places=12)
                for k, label in [("diff", "pp"), ("low", "project_low_pp"), ("high", "project_high_pp")]:
                    self.assertAlmostEqual(old[k] * 100, row[label], places=11)

    def test_published_counts(self):
        for key, expected in {
            ("hard", "flat", "full"): (3824, 1022, 1085, 196, 133),
            ("hard", "flattext", "fulltext"): (3824, 1537, 1575, 140, 102),
            ("seen", "flat", "turn"): (2675, 707, 785, 129, 51),
            ("seen", "flat", "full"): (2675, 707, 780, 174, 101),
            ("seen", "flattext", "fulltext"): (2675, 1117, 1158, 121, 80),
            ("signature_same", "flat", "full"): (2426, 636, 706, 160, 90),
        }.items():
            self.assertEqual(tuple(self.rows[key][k] for k in
                                   ("n", "base_hits", "other_hits", "wins", "losses")), expected)

    def test_partitions(self):
        for a, b in audit.PAIRS:
            for total, x, y in [("hard", "seen", "unseen"),
                                ("seen", "signature_same", "signature_changed")]:
                for field in ("n", "wins", "losses", "net", "both_hits", "both_blank",
                              "missing_rows", "both_rank_gt10"):
                    self.assertEqual(self.rows[total, a, b][field],
                                     self.rows[x, a, b][field] + self.rows[y, a, b][field])

    def test_gap(self):
        for scope, keys in self.scopes.items():
            pairs = [r for r in self.tables["joint.csv"] if r["scope"] == scope]
            self.assertEqual(sum(r["count"] for r in pairs), len(keys))
            net = sum(r["count"] * (r["turn_minus_flat"] - r["fulltext_minus_flattext"]) for r in pairs)
            terms = [r["net"] for r in self.tables["gap.csv"] if r["scope"] == scope]
            self.assertEqual(terms[2], net)
            self.assertEqual(terms[0] + terms[1], net)
            self.assertEqual(net, self.rows[scope, "flat", "turn"]["net"]
                             - self.rows[scope, "flattext", "fulltext"]["net"])

    def test_controls(self):
        cases = sorted(self.scopes["seen"])
        a, b = [np.array([(self.ranks[v][c] or 10**6) <= 10 for c in cases])
                for v in ("flat", "turn")]
        same, delta = audit.paired(a, a)
        self.assertEqual((same["paired_p"], same["wins"], same["losses"]), (1, 0, 0))
        self.assertFalse(delta.any())
        ab, d = audit.paired(a, b)
        ba, reverse = audit.paired(b, a)
        self.assertEqual(ab["wins"], ba["losses"])
        self.assertEqual(ab["paired_p"], ba["paired_p"])
        np.testing.assert_array_equal(d, -reverse)
        totals = [-2, 0, 4, 7, -1]
        null = [abs(np.dot(s, totals)) >= abs(sum(totals))
                for s in itertools.product((-1, 1), repeat=len(totals))]
        self.assertEqual(audit.sign_p(totals), np.mean(null))

    def test_invalid_inputs(self):
        broken = self.data.copy()
        broken["LLM_CASES_2.txt"] = broken["LLM_CASES.txt"]
        with self.assertRaisesRegex(ValueError, "partition"):
            audit.unpack(broken)
        name = "results/ranks-sealed-prose.csv.gz"
        broken = self.data.copy()
        broken[name] += broken[name].splitlines()[1] + "\n"
        with self.assertRaisesRegex(ValueError, "duplicate"):
            audit.unpack(broken)

    def test_byte_replay(self):
        for name, rows in self.tables.items():
            self.assertEqual(audit.encode(rows), (audit.HERE / name).read_bytes())


if __name__ == "__main__":
    unittest.main()
