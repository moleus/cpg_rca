"""Offline cross-checks using published counts only."""

import unittest
from collections import Counter
from itertools import product

from fifteenth_verify import BASE, keyed
from sixteenth_followup import HUNK, overlaps

ROOT = BASE / "sixteenth"
VIEWS = ("all", "first", "short", "no_stack", "no_log")


class Quality(unittest.TestCase):
    def test_patch_boundaries(self):
        for old, want in (("9,0", False), ("10,0", True), ("12,0", False),
                          ("12", True), ("9,2", True), ("13", False)):
            h = HUNK.search(f"@@ -{old} +10,2 @@".encode())
            self.assertEqual(overlaps(h, 10, 12), want)

    def test_methods(self):
        refs = keyed(ROOT / "eligibility.csv")
        spans = keyed(ROOT / "followup/spans.csv")
        missing = keyed(ROOT / "followup/missing.csv")
        self.assertEqual(refs.keys(), spans.keys())
        self.assertEqual(refs.keys(), missing.keys())
        for k, row in spans.items():
            n = int(row["edit_keys"])
            self.assertEqual(n, int(refs[k]["gold"]))
            self.assertEqual(n + int(row["span_only"]), int(row["touched_spans"]) + int(row["key_only"]))
            self.assertEqual(row["span_only"], missing[k]["outside_catalogue"])
            self.assertLessEqual(int(missing[k]["bodyless"]), int(row["span_only"]))
            self.assertLessEqual(int(row["hunks_in_key"]), int(row["hunks_in_span"]))
        links = keyed(ROOT / "followup/locations.csv", "issue", "method", "view", "mode")
        paths = keyed(ROOT / "variable-census/paths.csv", "issue", "method", "view", "mode")
        self.assertEqual(links.keys(), paths.keys())
        for k, r in links.items():
            self.assertEqual(r["steps"], paths[k]["steps"])
            self.assertEqual(bool(r["start"]), int(r["steps"]) > 0)
            self.assertEqual(r["distance"] == "0", r["intersects"] == "1")

    def test_start_changes(self):
        rows = keyed(ROOT / "excerpt/cases.csv", "view", "issue")
        calls = keyed(ROOT / "followup/calls.csv", "view", "issue")
        ids = keyed(ROOT / "all-audit.csv")
        self.assertEqual(set(rows), set(product(VIEWS, ids)))
        self.assertEqual(rows.keys(), calls.keys())
        for (v, k), row in rows.items():
            c = calls[v, k]
            self.assertEqual(int(row["any_root"]), int(row["anchors"]) + int(row["stack"]) > 0)
            self.assertEqual(int(row["hit"]), 0 < int(row["supplied"]) <= 10)
            self.assertEqual(c["positive"], row["bothcall_targets"])
            self.assertEqual(int(c["positive"]) + int(c["starts"]), int(c["inclusive"]))
            self.assertEqual(int(c["inclusive"]), int(calls["all", k]["inclusive"])
                             + int(c["absent_to_positive"]) - int(c["lost"]))
            if v == "all":
                for col in ("values_targets", "receiver_targets", "bothcall_targets", "supplied"):
                    self.assertEqual(row[col], ids[k][col])
            other = rows[row["projection"], k]
            for col in row.keys() - {"view"}:
                self.assertEqual(row[col], other[col])

    def test_paired_statistics(self):
        rows = keyed(ROOT / "excerpt/cases.csv", "view", "issue")
        groups = keyed(ROOT / "excerpt/paired.csv", "group", "view", "endpoint")
        self.assertEqual(len(groups), 40)
        for (group, view, endpoint), r in groups.items():
            effects = Counter()
            pairs = []
            for (v, k), x in rows.items():
                if v != view or (group == "without_jclouds" and x["repo"] == "jclouds"):
                    continue
                a = int(rows["all", k][endpoint]) > 0
                b = int(x[endpoint]) > 0
                effects[x["repo"]] += b - a
                pairs.append((a, b))
            deltas = list(effects.values())
            p = sum(abs(sum(s * d for s, d in zip(signs, deltas))) >= abs(sum(deltas))
                    for signs in product([-1, 1], repeat=len(deltas))) / (2 ** len(deltas))
            self.assertEqual(p, float(r["p_project"]))
            self.assertEqual((len(pairs), len(effects)), (int(r["n"]), int(r["repos"])))
            self.assertEqual((pairs.count((0, 1)), pairs.count((1, 0))), (int(r["gain"]), int(r["loss"])))
            self.assertEqual(round(100 * sum(deltas) / len(pairs), 3), float(r["delta_pp"]))


if __name__ == "__main__":
    unittest.main()
