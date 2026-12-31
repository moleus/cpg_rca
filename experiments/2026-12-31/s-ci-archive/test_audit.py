"""Offline checks with synthetic identifiers and no CI data."""
import unittest

import audit


def tree():
    return {
        "truncated": False, "sha": audit.ARCHIVE,
        "tree": [{"path": f"Team/Project/{n}.tar.bz", "type": "blob", "size": 1}
                 for n in (100, 200)]
    }


def row(number, repo="team/project"):
    return {"repo": repo, "lang": "Java", "failed_job": {"build_id": number},
            "passed_job": {"build_id": 200}}


class CheckJoin(unittest.TestCase):
    def test_incomplete_or_wrong_tree_is_an_error(self):
        for change in ({"truncated": True}, {"sha": "other"}):
            with self.assertRaises(ValueError):
                audit.index({**tree(), **change})

    def test_empty_or_ambiguous_object_is_an_error(self):
        for entry in ({"size": 0}, {"path": "Other/Project/200.tar.bz"}):
            data = tree()
            data["tree"][0].update(entry)
            with self.assertRaises(ValueError):
                audit.index(data)

    def test_matrix_rows_collapse_by_build_and_unknown_finish_blocks_eligibility(self):
        result = audit.summarize([row(100), row(100), dict(row(100), lang="Python")], tree())
        self.assertEqual(result["exclusive_outcomes"]["rows"]["exact_match"], 2)
        self.assertEqual(result["exclusive_outcomes"]["distinct_failed_builds"]["exact_match"], 1)
        self.assertEqual(result["diagnostics"]["distinct_build_pairs_with_both_matching"], 1)
        self.assertEqual(result["from_pinned_sources_only"]["eligible_cases"], [])
        self.assertFalse(result["from_pinned_sources_only"]["pre_fix_order_known"])

    def test_never_substitute_job_id_or_success_or_another_project(self):
        record = row(None)
        record["failed_job"]["job_id"] = 100
        result = audit.summarize([record, row(100, "other/project"), row(150)], tree())
        counts = result["exclusive_outcomes"]["rows"]
        self.assertEqual(counts["missing_key"], 1)
        self.assertEqual(counts["project_absent"], 1)
        self.assertEqual(counts["id_absent_inside_span"], 1)
        self.assertEqual(counts["exact_match"], 0)
        self.assertEqual(result["diagnostics"]["failed_ids_in_tree_ignoring_project"], 1)
        self.assertEqual(result["diagnostics"]["distinct_passed_builds_matching"], 1)

    def test_exclusive_id_ranges(self):
        result = audit.summarize([row(n) for n in (99, 100, 101, 200, 201)], tree())
        counts = result["exclusive_outcomes"]["distinct_failed_builds"]
        self.assertEqual(counts["id_below_minimum"], 1)
        self.assertEqual(counts["id_above_maximum"], 1)
        self.assertEqual(counts["id_absent_inside_span"], 1)
        self.assertEqual(sum(counts.values()), 5)

    def test_new_fields_trigger_manual_review(self):
        data = row(100)
        data["failed_job"]["finished_at"] = "2021-01-01T00:00:00Z"
        with self.assertRaises(ValueError):
            audit.summarize([data], tree())

    def test_unpinned_catalog_is_an_error(self):
        with self.assertRaises(ValueError):
            audit.pinned_inputs(b"[]", b"{}")


if __name__ == "__main__":
    unittest.main()
