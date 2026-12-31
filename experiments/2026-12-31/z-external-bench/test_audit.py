"""Offline safeguards. No real reports or logs."""
import json
import unittest

import audit


class MetadataTest(unittest.TestCase):
    def test_prefix_required(self):
        rows = audit.parse_bench("Group\tProject\tBugID\thasSTrace\n"
                                 "g\tAA\t4\t1\ng\tBB\t4\t0\n", True)
        self.assertEqual(audit.prefix_counts(rows), {"AA": 1, "BB": 1})
        self.assertEqual(len({"AA-4"} & rows.keys()), 1)

    def test_duplicate_and_unknown_flag(self):
        head = "Group\tProject\tBugID\thasSTrace\n"
        for body in ("g\tAA\t4\t1\n" * 2, "g\tAA\t4\t?", "g\tAA\tX\t0"):
            with self.assertRaises(ValueError):
                audit.parse_bench(head + body, True)

    def test_selection(self):
        rows = [f"abc-{n}" for n in range(50)] + ["ABC-5", "abc-5"]
        cases = audit.b_selection("report.id\n" + "\n".join(rows), "Abc")
        self.assertEqual(len(cases), 32)
        self.assertEqual(cases, audit.b_selection("report.id\n" + "\n".join(reversed(rows)), "Abc"))

    def test_published_counts(self):
        data = json.loads((audit.HERE / "aggregate.json").read_text())
        stats = data["bench"]
        for cohort in ("sealed", "B_selected"):
            def n(key):
                return sum(stats[cohort + "_in_" + key].values())
            self.assertEqual(n("AP") + n("features") - stats[cohort + "_in_both"],
                             stats[cohort + "_in_either"])
        self.assertIsNone(data["logloc_paper"]["exact_issue_overlap"])
        self.assertIsNone(stats["B_scored_key_overlap"])
        self.assertIsNone(stats["J_scored_key_overlap"])
        self.assertEqual(sum(data["pilot_metadata_only"]["feature_rows"].values()), 10)
        self.assertEqual(len(data["metadata_sha256"]), 20)


if __name__ == "__main__":
    unittest.main()
