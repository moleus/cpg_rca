"""Small independent checks on the gate, simulator, pairing and resampling."""

import itertools
import unittest
from dataclasses import fields, replace

from evaluation import (bootstrap, contrasts, describe, family_total, gate_state,
                        percentile, policies, pool, verdict)
from gate import Evidence, expand
from simulation import (CFG, CUTS, Observation, Truth, exclusion, families,
                        family_rates, predict, simulate)


class GateTests(unittest.TestCase):
    def setUp(self):
        self.obs = Observation(tuple(range(40)), tuple(range(40)), True, 1,
                               0.80, True, (5, 6, 39))

    def test_allowed_fields_and_boundary(self):
        self.assertEqual([x.name for x in fields(Evidence)],
                         ["index_ready", "anchor_matches", "relationship_confidence",
                          "unresolved_symbol", "text_top_tie"])
        yes = Evidence(True, 1, 0.80, True, False)
        self.assertTrue(expand(yes, CUTS[0]))
        self.assertFalse(expand(replace(yes, relationship_confidence=0.7999), CUTS[0]))
        self.assertFalse(expand(replace(yes, relationship_confidence=float("nan")), CUTS[0]))
        self.assertFalse(expand(replace(yes, unresolved_symbol=False), CUTS[0]))
        self.assertTrue(expand(replace(yes, unresolved_symbol=False, text_top_tie=True), CUTS[0]))

    def test_all_combinations_monotone(self):
        for state in itertools.product([True, False], [0, 1, 3], CFG["confidence_levels"],
                                       [True, False], [True, False]):
            e = Evidence(*state)
            use = [expand(e, cut) for cut in sorted(CUTS)]
            self.assertEqual(use, sorted(use, reverse=True))
            self.assertEqual(expand(e, CUTS[0]), gate_state(e) == "expanded")

    def test_equal_budgets_and_deduplication(self):
        d = predict(self.obs)
        self.assertEqual(d.text, tuple(range(39, 29, -1)))
        self.assertEqual(d.graph, (39, 6, 5, 38, 37, 36, 35, 34, 33, 32))
        self.assertEqual(d.use, (True, True, False))
        tied = self.obs._replace(scores=(1,) * 40, unresolved=False)
        self.assertTrue(predict(tied).use[0])
        self.assertEqual(predict(tied).text, tuple(range(10)))
        with self.assertRaises(ValueError):
            predict(self.obs._replace(neighbors=(1, 1, 3)))

    def test_fallback_and_ambiguous_anchor(self):
        for changed in [dict(index_ready=False), dict(anchor_matches=0)]:
            d = predict(self.obs._replace(**changed))
            self.assertFalse(any(d.use))
            self.assertEqual(d.graph, d.text)
        d = predict(self.obs._replace(anchor_matches=3))
        self.assertFalse(any(d.use))
        self.assertNotEqual(d.graph, d.text)

    def test_relabeling_changes_only_evaluation(self):
        blind = {("example",): (predict(self.obs), self.obs.neighbors)}
        def score(cause):
            truth = Truth(cause, (1, 2, 3))
            return describe(blind, {("example",): truth})[0]["example"][0][:2]
        self.assertEqual(score(5), (False, True))
        self.assertEqual(score(30), (True, False))
        self.assertEqual(blind[("example",)][0], predict(self.obs))
        with self.assertRaises(ValueError):
            describe(blind, {})


class GeneratorTests(unittest.TestCase):
    def test_split_is_by_family(self):
        ranges = [families(s) for s in ("train", "dev", "test")]
        self.assertEqual([len(s) for s in ranges], [32, 24, 64])
        self.assertEqual([f for s in ranges for f in s], list(range(120)))
        self.assertEqual(CFG["projects_per_family"], 2)

    def test_eligibility_priority(self):
        self.assertEqual(exclusion(False, False), "missing_report")
        self.assertEqual(exclusion(True, False), "missing_snapshot")
        self.assertIsNone(exclusion(True, True))

    def test_null_route_probability(self):
        for family in families("train"):
            self.assertEqual(family_rates(family, "null")[0], CFG["fanout"] / CFG["methods"])

    def test_paired_stale_changes_only_neighbors(self):
        changed = 0
        for i in range(40):
            key = (0, 1, i)
            def draw(world):
                return simulate(key, family_rates(0, world), CFG["worlds"][world]["calibration"])
            reason, obs, label = draw("reference")
            reason2, stale, label2 = draw("stale")
            self.assertEqual((reason, label), (reason2, label2))
            if not reason:
                self.assertEqual(obs._replace(neighbors=stale.neighbors), stale)
                self.assertEqual(predict(obs).use, predict(stale).use)
                changed += obs.neighbors != stale.neighbors
        self.assertGreater(changed, 0)


class MetricTests(unittest.TestCase):
    def test_exhaustive_pairing(self):
        # Every 3-query table, including local gains, losses and ties.
        cases = [(t, g, a, (s,)) for t, g, a, s in itertools.product([0, 1], repeat=4)
                 if a or (t == g and not s)]
        for rows in itertools.product(cases, repeat=3):
            totals = family_total(rows, 0)
            p, c = policies(totals), contrasts(totals)
            picked = [g if u[0] else t for t, g, _, u in rows]
            self.assertEqual(p["selective"]["hits"], sum(picked))
            self.assertEqual(p["graph"]["hits"], sum(r[1] for r in rows))
            self.assertEqual(p["selective"]["fallback_misses"],
                             sum(not t and not u[0] for t, _, _, u in rows))
            for alt in ["text", "graph"]:
                self.assertAlmostEqual(c["utility_vs_" + alt],
                                       p["selective"]["utility"] - p[alt]["utility"])
            self.assertEqual(totals.graph_losses - totals.losses,
                             sum(s > r[1] for s, r in zip(picked, rows)))
            self.assertEqual(totals.graph_gains - totals.gains,
                             sum(s < r[1] for s, r in zip(picked, rows)))

    def test_undefined_and_family_matched_random(self):
        first = family_total([(0, 1, 1, (1,)), (0, 0, 1, (0,))], 0)
        second = family_total([(1, 0, 1, (0,))], 0)
        self.assertIsNone(contrasts(second)["miss_risk_on_calls"])
        self.assertEqual(pool([first, second]).random_net, 0.5)
        self.assertAlmostEqual(contrasts(pool([first, second]))["utility_vs_matched_random"], 0.5/3)
        with self.assertRaises(ValueError):
            family_total([(1, 0, 0, (0,))], 0)

    def test_bootstrap_whole_families_and_empty_calls(self):
        first = family_total([(0, 1, 1, (1,))] * 2, 0)
        other = family_total([(0, 0, 0, (0,))], 0)
        intervals = bootstrap([first, other])
        self.assertEqual(intervals["coverage"], {"valid": 4000, "lo": 0.0, "hi": 1.0})
        self.assertTrue(0 < intervals["miss_risk_on_calls"]["valid"] < 4000)
        self.assertAlmostEqual(contrasts(pool([first, other]))["coverage"], 2/3)
        self.assertEqual(percentile([3, 5, 4, 1], 0.5), 3)
        self.assertIsNone(percentile([], 0.5))

    def test_decision_is_conjunctive(self):
        results = {w: {"contrasts": {"utility_vs_text": 0.01},
                       "intervals": {"utility_vs_text": {"lo": 0.01},
                                     "utility_vs_graph": {"lo": 0.01}}}
                   for w in CFG["worlds"]}
        self.assertTrue(verdict(results)["passes_all"])
        results["stale"]["contrasts"]["utility_vs_text"] = -0.01
        self.assertFalse(verdict(results)["passes_all"])


if __name__ == "__main__":
    unittest.main()
