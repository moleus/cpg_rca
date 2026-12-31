"""Offline checks. Small constructed inputs here never enter the study."""
import csv
import json
from pathlib import Path
import tempfile
import unittest

import audit
from rank import BUDGET, blocks, digest, predict

HERE = Path(__file__).parent
STORED = HERE / "results"


class GuardTests(unittest.TestCase):
    def test_strict_order(self):
        times = [f"2018-11-05T12:00:0{i}Z" for i in range(4)]
        self.assertEqual(audit.chronological_margin(*times), 1)
        for end in times[1:]:
            with self.assertRaises(ValueError):
                audit.chronological_margin(end, *times[1:])
        with self.assertRaises(ValueError):
            audit.chronological_margin(times[0][:-1], *times[1:])

    def test_prior_pass_and_no_archive(self):
        self.assertEqual(audit.exclusion("passing_passing", False, True), "original_build_passed")
        self.assertEqual(audit.exclusion("failing_passing", False, False),
                         "no_exact_build_in_either_archive")
        with self.assertRaises(ValueError):
            audit.exclusion("failing_passing", True, False)

    def test_changes_to_freeze_stop_scoring(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            (out / "predictions.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "manifest"):
                audit.score(out, out, False)

    def test_signal_and_candidate_boundaries(self):
        names = [f"src/main/java/example/N{i}.java" for i in range(15)]
        test = "src/test/java/example/N9Test.java"
        log = ("N4 N4 N4\nTests run: 1, Failures: 1, Errors: 0, Skipped: 0, <<< FAILURE!\n"
               " at example.N9Test.run(N9Test.java:8)\n\n at example.N5.run(N5.java:3)")
        result = predict(names + [test, names[0], "README"], [log])
        self.assertEqual(result["candidate_count"], len(names))
        self.assertEqual(result["frequency"][0], digest(names[4]))
        self.assertEqual(result["frame_first"][0], digest(names[9]))
        self.assertEqual(result["distinct_frame_matches"], 1)
        self.assertEqual(result, predict(list(reversed(names)), [log]))
        self.assertFalse(blocks(log.replace("Failures: 1", "Failures: 0")))
        with self.assertRaises(ValueError):
            predict(names, ["BUILD FAILURE"])

    def test_recorded_cohorts(self):
        with (STORED / "survey.csv").open() as source:
            rows = list(csv.DictReader(source))
        self.assertEqual([int(r["bears_id"]) for r in rows], audit.PRIMARY + audit.EXPLORATORY)
        self.assertNotIn(audit.CASE, audit.PRIMARY + audit.EXPLORATORY)
        self.assertTrue(all(int(r["displayed_fix_to_reproduction_seconds"]) > 0 for r in rows))
        counts = json.loads((STORED / "coverage.json").read_text())
        self.assertEqual(counts["catalog_kth_matches"], {"195": "failing_passing", "208": "passing_passing"})
        self.assertEqual(counts["catalog_repairnator_matches"], [])
        self.assertEqual(counts["retained_kth_matches"], [])
        for group, n, passed in [("primary", 16, 14), ("exploratory", 4, 0)]:
            summary = counts["pilot"][group]
            self.assertEqual(summary["n"], n)
            self.assertEqual(summary["excluded"].get("original_build_passed", 0), passed)
            self.assertEqual(sum(summary["excluded"].values()), n)
            self.assertIsNone(summary["paired_top10"])

    def test_recorded_pair(self):
        ranking = audit.locked(STORED)
        outcome = json.loads((STORED / "case.json").read_text())
        evidence = json.loads((STORED / "evidence.json").read_text())
        self.assertEqual(len(evidence["jobs"]), 2)
        self.assertEqual(ranking["candidate_count"], 732)
        self.assertEqual(audit.chronological_margin(
            evidence["build_end"], outcome["fixing_ci_commit_at"],
            outcome["fixing_build_started"], outcome["fixing_build_finished"]), 6933)
        for key in ("frequency", "frame_first"):
            self.assertEqual(len(set(ranking[key])), BUDGET)
            self.assertNotIn(outcome["changed_production_path_sha256"], ranking[key])
            self.assertFalse(outcome["paired"][key]["hit_at_10"])


if __name__ == "__main__":
    unittest.main()
