"""Offline regression and negative checks. No external Java or internet required."""
import json
from itertools import permutations
import unittest

import agreement
import interventions
import mapping
import published
import sensitivity
from evidence import HERE


def result(name):
    return json.loads((HERE / "results" / (name + ".json")).read_text())


def form(groups, status="localizable"):
    return [{"case": "x", "basis": "ref", "status": status, "sets": groups}]


class Identity(unittest.TestCase):
    def test_owner(self):
        idx = [(1, 10, "outer"), (3, 5, "inner"), (11, 12, "next")]
        self.assertIn("inner", mapping.adjacent(idx, 3))
        self.assertIsNone(mapping.adjacent(idx, 10))
        self.assertIsNone(mapping.adjacent(idx, 2))
        self.assertIsNone(mapping.owner(idx + [(3, 5, "other")], 4))

    def test_strict_context(self):
        idx = [(1, 2, "one"), (3, 4, "two")]
        old = ["a","b","a","b"]
        block = [" a\n", "-c\n", " b\n"]
        self.assertEqual(mapping.strict_context(old, "-1,3 +1,2", block, idx), "exact")
        self.assertEqual(mapping.strict_context(old, "-1,3 +2,2", block, idx), "multiple")
        self.assertEqual(mapping.strict_context(old, "-1,3 +2,2", [" b\n","-c\n"," a\n"], idx),
                         "gap_without_shared_owner")

    def test_real_cases(self):
        s = result("snapshots")
        self.assertEqual({k:v["old_targets"] for k,v in s.items()},
                         dict(G4=10, G7=2, G8=3, G9=1, Compress15=1, Compress30=1, Collections8=2))
        self.assertEqual(s["Compress15"]["both"], 1)
        self.assertEqual(s["Compress30"]["gap_only"], 1)
        self.assertEqual(sum(v["strict_context_admissible"] for v in s.values()), 3)
        self.assertEqual(sum(not f["isolated_matches_header"] for v in s.values()
                             for f in v["files"].values()), 1)

    def test_executable_minima(self):
        a, b = result("first-pass"), result("extended")
        for run in (a, b):
            for case, batch in run.items():
                group = interventions.PLAN[case][0]
                self.assertEqual([r["variant"] for r in batch["trials"]],
                                 [s or "-" for s in interventions.subsets(group)])
                for tests, expected in batch["minima_executable"].items():
                    self.assertEqual(interventions.minimal(batch["trials"], tests), expected)
        self.assertEqual(a["G7"]["minima_executable"]["long int"], ["LI"])
        self.assertEqual(a["Compress15"]["minima_executable"]["empty different equal"], ["NC"])
        self.assertEqual(b["G9"]["minima_executable"][interventions.PLAN["G9"][1][-1]], ["WT"])
        self.assertEqual(a["G9"]["minima_executable"]["stream tree adapter_stream adapter_tree"], ["W"])
        self.assertEqual([r["variant"] for r in b["G9"]["trials"] if r["compile"] != "ok"], ["T","TA"])

    def test_nonmonotonic(self):
        rows = [{"variant": s, "compile": "ok", "checks": {"x": "ok" if s in ("A","ABC") else "fail"}}
                for s in interventions.subsets("ABC")]
        self.assertEqual(interventions.minimal(rows, "x"), ["A"])

    def test_published(self):
        b = result("published-actual")["B"]
        self.assertEqual(b["initial"]["any"], published.summarize([(1,1)]*33+[(0,1)]*2+[(0,0)]*6))
        self.assertEqual(b["initial"]["all"], published.summarize([(1,1)]*32+[(0,1)]*2+[(0,0)]*7))
        self.assertEqual(b["replication"]["any"], b["replication"]["all"])
        variants = result("conditional-B")["two_singletons"]
        self.assertEqual(len(variants), 16)
        self.assertEqual({r["delta_pp"] for r in variants}, {-4.878, -2.439, 0, 2.439, 4.878})

    def test_bad_budget(self):
        with self.assertRaises(ValueError):
            published.pair({"n_gold":1, "BM25_targets":1, "BM25_false":50, "BM25_first":1}, False)


class Synthetic(unittest.TestCase):
    def test_unchanged(self):
        self.assertEqual(result("synthetic"), sensitivity.run())

    def test_exact_ties(self):
        for k in (1, 3):
            sets = sensitivity.selections([5,5,5,5,5], k)
            self.assertTrue(all(len(s) == k for s in sets))
            self.assertEqual(sets[0], frozenset(range(k)))
            for event in ("any", "all", "sufficient"):
                model = {"minimal":[[1,2],[4]], "proxy":[0]}
                actual = [sensitivity.evaluate(s, model)[event] for s in sets]
                brute = [sensitivity.evaluate(set(order[:k]), model)[event] for order in permutations(range(5))]
                self.assertEqual(sum(actual)*len(brute), sum(brute)*len(actual))

    def test_family(self):
        model = {"minimal":[[0,1],[0,2]], "proxy":[0,1,2]}
        self.assertEqual(sensitivity.evaluate({0}, model)["sufficient"], False)
        self.assertEqual(sensitivity.evaluate({0,1}, model)["sufficient"], True)
        self.assertEqual(sensitivity.evaluate({0,1}, model)["all"], False)
        self.assertEqual(sensitivity.evaluate({0}, model)["any"], True)

    def test_agreement(self):
        joint = form([["a","b"]])
        alt = form([["a"],["b"]])
        r = agreement.compare(joint,alt,{"x":["a","b"]})
        self.assertEqual(r["exact_families"], 0)
        self.assertEqual(r["mean_jaccard"], 1)
        self.assertIsNone(r["status"]["kappa"])
        self.assertEqual(agreement.compare(joint, form([["b","a"]]))["exact_families"], 1)
        self.assertIsNone(agreement.compare(joint, form([], "absent"))["mean_jaccard"])
        self.assertEqual(agreement.categorical([("a","b"),("b","a")])["kappa"], -1)

    def test_validation(self):
        valid = form([["a"]])
        for bad in (form([["a"],["a","b"]]), form([["a","a"]]), form([["c"]]), valid*2,
                    form([]), form([["a"]], "partial"), form([["a"]], "other")):
            with self.assertRaises(ValueError):
                agreement.compare(valid,bad,{"x":["a","b"]})
        with self.assertRaises(ValueError):
            agreement.compare(valid,valid,{"x":["a"], "y":["z"]})


if __name__ == "__main__":
    unittest.main()
