import unittest

from end_aliases import reconcile


def sample_row(mid, end, score="", path="p/A.java", start=10, name="read"):
    return ["issue", mid, f"{path}:{start}-{end} {name}", "1", score, ""]


class Boundaries(unittest.TestCase):
    def reason(self, rows):
        return [r[-1] for r in reconcile(rows)]

    def test_only_end_differs(self):
        rows = [sample_row("1", 11), sample_row("u1", 12, "0")]
        self.assertEqual(self.reason(rows), ["unique"])
        for key in (dict(path="q/A.java"), dict(start=9), dict(name="Read")):
            self.assertEqual(self.reason([sample_row("1", 11, **key), rows[1]]), ["no_numeric"])

    def test_zero_score_still_occupies_declaration(self):
        self.assertEqual(self.reason([sample_row("1", 11, "0"), sample_row("u1", 12, "1")]),
                         ["multiple_prior"])

    def test_more_than_one_numeric(self):
        self.assertEqual(self.reason([sample_row("1", 12), sample_row("2", 12),
                                      sample_row("u1", 15, "1")]), ["multiple_numeric"])

    def test_competing_prior_and_matched_prior(self):
        rows = [sample_row("1", 12), sample_row("u1", 15, "1"), sample_row("u2", 16, "0")]
        self.assertEqual(self.reason(rows), ["multiple_prior"] * 2)
        self.assertEqual(self.reason([sample_row("2", 13, "1"), *rows]), ["multiple_both"] * 2)

    def test_exact_key_cannot_be_unmatched(self):
        with self.assertRaises(AssertionError):
            self.reason([sample_row("1", 11), sample_row("u1", 11, "1")])
