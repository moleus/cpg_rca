"""Reconcile published clipping interventions without any source or local arrays."""

import itertools
import unittest
from collections import Counter

from body_clipping_score import DEST, MODELS, ROOT, VIEWS
from verify_transfer_lab import index, read


class ClippingResults(unittest.TestCase):
    def test_paired_results(self):
        ref = index(ROOT / "transfer/development.csv")
        cuts = {
            (r["issue"], r["model"]): r for r in read(ROOT / "transfer/cutoffs.csv")
        }
        rows = read(DEST / "cases.csv")
        summary = {(r["model"], r["view"]): r for r in read(DEST / "summary.csv")}
        self.assertEqual(len(ref), 79)
        self.assertEqual(len(rows), 79 * 9 * 3)
        self.assertEqual(len(summary), 27)
        self.assertEqual(
            read(DEST / "changes.csv"), [r for r in rows if int(r["hit_delta"])]
        )
        for model, view in itertools.product(MODELS, VIEWS):
            block = [r for r in rows if r["view"] == view and r["model"] == model]
            self.assertEqual(len(block), 79)
            self.assertEqual({r["issue"] for r in block}, ref.keys())
            totals = summary[model, view]
            diffs = []
            projects = Counter()
            for r in block:
                k = r["issue"]
                old, new = int(ref[k][model]), int(r["rank"])
                self.assertEqual(int(r["available"]), old)
                self.assertEqual(r["repo"], ref[k]["repo"])
                self.assertTrue(1 <= new <= int(ref[k]["pool"]))
                self.assertTrue(int(r["first"]) <= 10 <= int(r["last"]))
                self.assertFalse(int(r["first"]) <= new < int(r["last"]))
                if view == "available" or r["features_changed"] == "0":
                    self.assertEqual(new, old)
                    self.assertEqual(r["scores"], cuts[k, model]["scores"])
                if view in ("logs_only", "one_log_only", "no_frames", "empty"):
                    self.assertEqual((r["frames"], r["points"]), ("0", "0"))
                diffs.append(int(new <= 10) - int(old <= 10))
                self.assertEqual(diffs[-1], int(r["hit_delta"]))
                projects[r["repo"]] += diffs[-1]
            self.assertEqual(
                int(totals["top10"]), sum(int(r["rank"]) <= 10 for r in block)
            )
            self.assertEqual(
                int(totals["top1"]), sum(int(r["rank"]) == 1 for r in block)
            )
            self.assertEqual(
                (int(totals["gains"]), int(totals["losses"])),
                (diffs.count(1), diffs.count(-1)),
            )
            for key, op in (("rank_up", int.__lt__), ("rank_down", int.__gt__)):
                self.assertEqual(
                    int(totals[key]),
                    sum(op(int(r["rank"]), int(r["available"])) for r in block),
                )
            # Exhaustively flip whole projects, including zero-change blocks.
            self.assertEqual(len(projects), 8)
            outcomes = [
                abs(sum(a * b for a, b in zip(signs, projects.values(), strict=True)))
                for signs in itertools.product((-1, 1), repeat=8)
            ]
            self.assertEqual(
                float(totals["p_project"]),
                sum(x >= abs(sum(diffs)) for x in outcomes) / len(outcomes),
            )


if __name__ == "__main__":
    unittest.main()
