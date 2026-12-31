"""Small regression, mathematical and budget checks. No external dependencies."""
import hashlib
import itertools
import json
from pathlib import Path
import unittest

from experiment import run, details
from model import Case, cases, cfg, language, match, projected, pushdown, reference


class ModelTests(unittest.TestCase):
    def test_fixed_point_and_bounded_stack(self):
        suite = list(cases())
        self.assertEqual(len(set(c.name for c in suite)), 90)
        for c in suite:
            with self.subTest(c.name):
                graph = pushdown(c.program)
                words = reference(c)
                self.assertEqual(words, projected(graph, c.limit)[0])
                self.assertEqual(words, projected(graph, c.limit, 8)[0])
                self.assertEqual(words, reference(Case("reversed", "", {
                    k: v[::-1] for k, v in reversed(list(c.program.items()))
                }, c.limit)))

    def test_recursive_balance_and_early_return(self):
        paired = Case("paired", "", {"r": ("fD",), "f": ("", "XfY")})
        self.assertEqual(reference(paired), {"D", "XYD", "XXYYD", "XXXYYYD"})
        compiled = cfg(paired.program)
        oracle = reference(paired)
        for n in range(8):
            for word in itertools.product("XYD", repeat=n):
                expected = "possible" if "".join(word) in oracle else "impossible"
                self.assertEqual(match(compiled, word)[0], expected, word)

    def test_unproductive_and_silent_recursion(self):
        p = {"r": ("fD",), "f": ("f",)}
        self.assertEqual(reference(Case("no-base", "", p)), set())
        self.assertEqual(match(cfg(p), "D")[0], "unknown")
        p["f"] = ("f", "")
        self.assertEqual(reference(Case("silent", "", p)), {"D"})
        self.assertEqual(match(cfg(p), "D")[0], "possible")

    def test_mutual_recursion(self):
        case = next(c for c in cases() if c.name == "mutual-1")
        self.assertEqual(reference(case), {"D", "XYD", "XUVYD", "XUXYVYD"})
        self.assertEqual(match(cfg(case.program), "XYVYD")[0], "impossible")

    def test_short_suffix_loses_the_callers_caller(self):
        for k, p in ((1, {"r": ("ffD",), "f": ("g",), "g": ("X",)}),
                     (2, {"r": ("ffD",), "f": ("g",), "g": ("h",), "h": ("X",)})):
            g = pushdown(p)
            self.assertIn("XD", projected(g, 3, k)[0])
            self.assertEqual({"XXD"}, projected(g, 3, k + 1)[0])

    def test_budget_is_never_a_successful_return(self):
        p = {"r": ("fD",), "f": ("X",)}
        self.assertEqual(match(cfg(p), "XD", depth=0)[0], "unknown")
        self.assertEqual(match(cfg(p), "XD", budget=1), ("unknown", 1))
        self.assertEqual(projected(pushdown(p, depth=0), 7)[0], set())
        with self.assertRaises(OverflowError):
            pushdown(p, budget=1)
        with self.assertRaises(OverflowError):
            language(["r"], {"r": [("A", "r")]}, {"r"}, 3, budget=3)
        with self.assertRaises(OverflowError):
            reference(Case("wide", "", {"r": ("A", "B")}), budget=1)

    def test_bad_fixtures_are_rejected(self):
        for p in ({"r": ("gD",)}, {"r": ("A", "A")}, {"r": ("",)}, {"r": ("Xr",)}):
            with self.assertRaises(ValueError):
                cfg(p)

    def test_epsilon_cycle_and_log_repetition(self):
        edges = {0: [("", 1)], 1: [("", 0), ("A", 1)]}
        self.assertEqual(language([0], edges, {1}, 3), ({"", "A", "AA", "AAA"}, 8))


class PinnedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary, rows = run(Path.cwd())
        cls.rows = {r["case"]: r for r in rows}

    def test_minimal_deletions(self):
        result = self.summary["mre_subsequences"]
        self.assertEqual(result["checked"], 38)
        both = result["witnesses"]["extra_and_missing"]
        self.assertEqual(both["program"], {"r": ["ffD"], "f": ["X"]})
        self.assertEqual((both["extra"], both["missing"], both["recursion_warning"]),
                         (["XD"], ["XXD"], 1))
        quiet = result["witnesses"]["extra_without_limit"]
        self.assertEqual(quiet["program"], {"r": ["fBfD"], "f": ["X"]})
        self.assertEqual((quiet["extra"], quiet["missing"], quiet["limited"]),
                         (["XBXBXD", "XD"], [], 0))

    def test_prior_mre(self):
        self.assertEqual(self.summary["original_probe_fixture_le6"], {"possible": 1, "impossible": 5460})
        self.assertEqual(self.summary["control_le6"]["up"], ["AXBXD", "AXD"])
        self.assertEqual(self.summary["control_le6"]["context"], ["AXBXD"])

    def test_exit_policy_and_cross_branch(self):
        tail = self.rows["one-0-0-log"]["models"]
        self.assertEqual(tail["up"]["accepted"], [])
        self.assertEqual(tail["up_native"]["accepted"], ["X"])
        self.assertEqual(tail["context"]["accepted"], ["X"])
        fork = self.rows["fork-1-0-log"]["models"]
        self.assertEqual(fork["up"]["extra"], ["AXD", "BXC"])
        self.assertEqual(fork["context"]["accepted"], ["AXC", "BXD"])

    def test_scale_and_diagnostics(self):
        for d in range(1, 7):
            r = self.rows[f"binary-{d}"]
            self.assertEqual(len(r["reference"]), 2**d)
            self.assertEqual(len(r["models"]["up"]["accepted"]), 4**d)
            self.assertEqual(r["models"]["context"]["accepted"], r["reference"])
        for r in self.rows.values():
            if r["group"] == "recursive":
                self.assertTrue(r["models"]["context"]["limited"])
                self.assertEqual(r["models"]["context"]["missing"], r["query"]["probe"]["unknown_valid"])
            else:
                self.assertEqual(r["models"]["context"]["accepted"], r["reference"])

    def test_exact_snapshot(self):
        expected = json.loads(Path(__file__).with_name("results.json").read_text())
        self.assertEqual(hashlib.sha256(details(self.rows.values()).encode()).hexdigest(),
                         expected["detail_sha256"])
        self.assertEqual(json.loads(json.dumps(self.summary)), expected)


if __name__ == "__main__":
    unittest.main()
