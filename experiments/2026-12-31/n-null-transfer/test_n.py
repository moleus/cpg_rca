"""Run after inputs.py has prepared the two upstream engines."""
import unittest
import numpy as np
from scipy.stats import binom

from design import project, leaf_rejections
from outcome import changed_keys, hunks, methods
from freeze import GAP, choose, EXCLUDE
from graph import draw
from predict import scores_to_ranks
from unittest.mock import patch


class Transfer(unittest.TestCase):
    def test_graph_counterexample(self):
        # 0 and 1 are sources, 2 and 3 are sinks, 4..13 are isolated.
        # 0 is observed. Target 2 has a fixed lexical score and is unseen.
        e = np.array([[0, 2], [1, 3]])
        for arcs in (e, np.array([[0, 3], [1, 2]])):
            d, _, dst = draw(14, arcs, [[0]], seed=20261231, debug=True)
            t = np.array([0., .1, 0.] + [.70]*10)
            degree = np.bincount(arcs.ravel(), minlength=14)[1:]
            ranks = scores_to_ranks(t, degree, d[:, 0, 1:])
            assert np.all(ranks[:2, 1] > 10)
            expected = np.r_[arcs[0, 1], dst[:, 0]] == 2
            assert np.any(expected) and not np.all(expected)
            for k in (1, 5, 10):
                np.testing.assert_array_equal(ranks[2:, 1] <= k, expected)

    def test_design_effect(self):
        x = np.arange(6)
        for icc in (0., .1, .3, .6):
            probs = project(.5, icc)
            self.assertAlmostEqual(probs @ x, 2.5)
            self.assertAlmostEqual(probs @ ((x-2.5)**2), 5*.25*(1+4*icc))
        np.testing.assert_allclose(project(.5, 0.), binom.pmf(x, 5, .5))

    def test_leaf_calibration(self):
        correct = leaf_rejections(8, 1)
        wrong = leaf_rejections(8, 25)
        self.assertAlmostEqual(correct["iid_snapshots_nominal"], wrong["whole_project_nominal"])
        self.assertLess(correct["iid_snapshots_nominal"], .05)
        self.assertGreater(wrong["iid_snapshots_nominal"], .3)
        self.assertLess(wrong["whole_project_first_Holm_gate"], .05/6)

    def test_span_and_comments(self):
        blob = b"class A {\n int f(){\n  return 3;\n }\n}\n"
        diff = b"@@ -1 +1 @@\n-// X\n+// Y\n@@ -3 +3 @@\n-  return 3;\n+  return 4;\n"
        self.assertEqual(list(hunks(diff)), [(3, False)])
        before, missed = changed_keys("A.java", blob, diff)
        self.assertEqual((len(before), missed), (1, 0))
        after = list(methods("A.java", blob.replace(b"3", b"4")))[0][-1]
        self.assertNotEqual(before[0], after)
        moved = list(methods("A.java", b"\n" + blob))[0][-1]
        self.assertEqual(before[0], moved)
        insert = b"@@ -2,0 +3 @@\n+ int x;\n@@ -4,0 +6 @@\n+ int y;\n"
        self.assertEqual(changed_keys("A.java", blob, insert), (before, 1))

    def test_screen(self):
        for phrase in ("possible fix", "https://example.com/pull/20", "diff --git a b"):
            self.assertTrue(EXCLUDE.search(phrase))

    def test_chronology_and_reuse(self):
        event = dict(repo_name="jhy/jsoup", t=1500000000, u=1500000000-1,
                     title="Report", body="at a.b.C.f(C.java:5)")
        lower = event["u"]-GAP
        with patch("freeze.chain", return_value=([lower-1, lower], ["ok", "late"])):
            groups, _ = choose([dict(event, number=i) for i in [3, 5]])
        group = groups["jhy/jsoup", "ok"]
        self.assertEqual(len(group), 2)
        self.assertEqual(group[0][0]["upper"], event["t"]+GAP)


if __name__ == "__main__":
    unittest.main()
