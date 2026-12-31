"""Synthetic controls only. No project, network or historical fixtures."""
from copy import deepcopy
import unittest

from audit import GAPS, join_release, rank
from gitcheck import bounds, witnesses
from live import duplicates, outcomes, tag_normalized
from methods import changed, patch_parts, transition
from sources import rewind


class AuditTests(unittest.TestCase):
    def test_release_join_rejects_ambiguous_pairs(self):
        row = dict(zip(GAPS, (1000, 1000, 0, 1000)), opened=2020)
        data = {"a/1/old": {"published": "2020-01-01T00:00:00Z"},
                "a/2/new": {"published": "2020-01-01T00:00:03Z"}}
        self.assertEqual(join_release(row, data)[:2], ("a/1/old", "a/2/new"))
        data["a/3/new"] = data["a/2/new"]
        with self.assertRaises(ValueError):
            join_release(row, data)

    def test_attachment_after_resolution(self):
        with self.assertRaisesRegex(ValueError, "chronology"):
            join_release(dict(zip(GAPS, (1, 1, -1, 1))), {})

    def test_year_and_coordinate(self):
        data = {"a/1/old": {"published": "2020-01-01T00:00:00Z"},
                "b/2/new": {"published": "2020-01-01T00:00:03Z"}}
        with self.assertRaises(ValueError):
            join_release(dict(zip(GAPS, (1000, 1000, 0, 1000)), opened=2020), data)

    def test_history(self):
        change = {"id": "8", "created": "2020-01-02T00:00:00Z",
                  "items": [{"field": "description", "fromString": "symptom", "toString": "later"}]}
        issue = {"fields": {"summary": "S", "description": "later", "created": "2020-01-01T00:00:00Z"},
                 "changelog": {"histories": [change], "startAt": 0, "total": 1}}
        self.assertEqual(rewind(issue), ("S\nsymptom", "S\nlater", 1))
        broken = deepcopy(issue)
        broken["changelog"]["total"] = 2
        with self.assertRaisesRegex(ValueError, "incomplete"):
            rewind(broken)
        change["items"][0]["toString"] = "unrelated"
        with self.assertRaisesRegex(ValueError, "broken"):
            rewind(issue)

    def test_metadata_normalization_is_narrow(self):
        # Only version lines of Javadoc can have expanded keywords ignored.
        self.assertEqual(tag_normalized(b" * @version $Id: 123 $"), [b" * @version $Id$"])
        self.assertNotEqual(tag_normalized(b' x = "$Id: 123 $";'), [b' x = "$Id$";'])

    def test_unknown_is_separate(self):
        self.assertEqual(outcomes(8, 3, 2), {"passed": 2, "failed": 1, "unknown": 5})
        with self.assertRaises(ValueError):
            outcomes(8, 1, 2)

    def test_overlap(self):
        rows = [("a", "One\nTwo"), ("b", "one TWO"), ("a", "one two"), ("a", "two")]
        self.assertEqual(duplicates(rows)["cross_project_identical"], 2)

    def test_any_target(self):
        self.assertEqual(rank(dict(targets=2, x="51 1"), "x"), 1)
        with self.assertRaises(ValueError):
            rank(dict(targets=2, x="51"), "x")

    def test_extrema_are_not_membership_guesses(self):
        self.assertEqual(bounds(5, 4), (4-10800, 5+10800))
        with self.assertRaises(ValueError):
            bounds(10801, 0)
        e = {"number": 0, "repo_name": "p", "t": 1000000, "u": 1000000}
        # Four distinct witnesses for the extrema, then add a second minimum.
        events = [dict(e, number=i, t=e["t"]+3600*x, u=e["u"]+3600*x)
                  for i, x in enumerate([8, 24, 50, 80])]
        links = {i: [("f", item["t"] + days*86400, True)]
                 for i, (item, days) in enumerate(zip(events, [3, 1, 5, 4]))}
        data = {"p": (["s"], [1000000], links)}
        self.assertEqual(len(witnesses(data, events, [(1, 5), (8, 80)])), 4)
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            witnesses(data, events+[events[1]], [(1, 5), (8, 80)])

    def test_insertion_and_proposal(self):
        before = b"class A {\n int f() {\n  return 3;\n }\n}"
        after = before.replace(b"  return", b"  int k = 1;\n  return")
        old, new = before.splitlines()[1:3], after.splitlines()[1:4]
        ok, method = transition(before, after, old, new)
        self.assertTrue(ok)
        self.assertEqual(method.name, "f")
        self.assertFalse(transition(before, before, old, new)[0])

    def test_documentation_and_outside_edits(self):
        before = b"class A {\n /** old */\n int f() {return 1;}\n}"
        after = before.replace(b"old", b"new").replace(b"\n}", b"\n int k;\n}")
        self.assertFalse(changed(before, before.splitlines(), after.splitlines()))

    def test_single_line_hunk_and_noisy_test(self):
        text = ("--- src/test/D\n+++ src/test/D\n@@ -0,0 +1 @@\n+test\n"
                "--- src/main/java/X.java\n+++ src/main/java/X.java\n@@ -3 +3 @@\n-a\n+b\n")
        self.assertEqual(patch_parts(text)[1:], ([b"a"], [b"b"]))
        with self.assertRaises(ValueError):
            patch_parts(text+text)


if __name__ == "__main__":
    unittest.main()
