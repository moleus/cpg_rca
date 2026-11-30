import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from eval.rca_rank import template_evidence


class TemplateEvidenceTests(unittest.TestCase):
    def run_cli(self, deck, *options):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp, "windows.json")
            path.write_text(json.dumps(deck), encoding="utf-8")
            return subprocess.check_output(
                [sys.executable, "-m", "eval.rca_rank", str(path),
                 "--window-seconds", "300", *options],
                cwd=Path(__file__).resolve().parents[1],
            )

    def test_existing_default_output_bytes(self):
        # Recorded from the original rca_rank CLI using the same two windows.
        output = self.run_cli({"before": [["orders", "ok", 10]], "after": [["orders", "ok", 10]]})
        self.assertEqual(output, b'{\n  "candidates": [],\n  "tied_at_budget": false,\n'
                         b'  "score_semantics": "inspection priority",\n  "scored_services": 1\n}\n')

    def test_cli_adds_separate_counts_without_mutating_existing_candidates(self):
        deck = {
            "before": [["pay", "secret classification", 10], ["pay", "paid order", 10]],
            "after": [["pay", "secret classification", 18], ["pay", "paid order", 2],
                      ["gateway", "request failed", 30]],
        }
        original = json.loads(self.run_cli(deck))
        output = self.run_cli(deck, "--template-evidence")
        result = json.loads(output)
        evidence = result.pop("template_evidence")
        self.assertEqual(result, original)
        self.assertNotIn(b"secret", output)
        self.assertNotIn(b"paid order", output)
        witness, = evidence["candidates"]
        self.assertEqual(witness["fingerprint"], hashlib.sha256(b" | paid order").hexdigest()[:16])
        self.assertEqual((witness["before_count"], witness["before_total"],
                          witness["after_count"], witness["after_total"]), (10, 20, 2, 20))
        self.assertAlmostEqual(witness["score"], 0.4)
        self.assertEqual((witness["templates_tied"], witness["direction"]), (2, "decrease"))
        self.assertEqual(evidence["abstentions"], {"missing_window": 1})

    def test_ties_compete_as_a_group_and_large_limits_are_capped(self):
        services = ["s" + str(i) for i in range(6)]
        before = [(s, "open", 10) for s in services]
        after = [(s, "closed", 10) for s in services]
        evidence = template_evidence(before, after, 20)
        self.assertEqual(evidence["limit"], 5)
        self.assertEqual(evidence["positive_services"], 6)
        self.assertTrue(evidence["tied_at_budget"])
        self.assertEqual(evidence["candidates"], [])
        peers = template_evidence(before[:2], after[:2], 2)["candidates"]
        self.assertEqual([(w["rank"], w["service"]) for w in peers], [(1, "s0"), (1, "s1")])

    def test_inadequate_support_and_no_change_are_distinct(self):
        before = [("small", "ok", 9), ("same", "ok", 10), ("gone", "ok", 10),
                  ("empty", None, 10)] + [("rare", w, 1) for w in "abcdefghij"]
        after = [("small", "ok", 10), ("same", "ok", 11), ("empty", "", 10)] + [
            ("rare", w, 1) for w in "klmnopqrst"]
        evidence = template_evidence(before, after, 5)
        self.assertEqual(evidence["candidates"], [])
        self.assertEqual(evidence["abstentions"], {"missing_window": 2, "small_window": 1,
                                                   "unchanged_share": 1, "small_template": 1})

    def test_long_service_names_and_raw_messages_are_bounded(self):
        service = "oversized-" * 300
        before = [(service, "GET /order/111?name=sensitive 200 -", 10)]
        after = [(service, "GET /order/222?q=private 500 -", 10)]
        evidence = template_evidence(before, after, 5)
        encoded = json.dumps(evidence)
        self.assertLess(len(encoded), 700)
        self.assertNotIn("sensitive", encoded)
        self.assertNotIn("private", encoded)
        self.assertEqual(evidence["candidates"][0]["service_sha256"], hashlib.sha256(service.encode()).hexdigest())


if __name__ == "__main__":
    unittest.main()
