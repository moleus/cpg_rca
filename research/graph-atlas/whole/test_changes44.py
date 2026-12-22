import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np

from whole.changes44 import (
    DAY,
    archive,
    bonuses,
    epoch,
    filter_history,
    query,
    records,
    scores,
    support,
    within_file,
)

CLOCK = epoch("2022-01-01T04:00:00.000+0400")


def event(i, days, subject, paths, authored=50):
    fields = ("", f"{i:040x}", str(CLOCK - days * DAY), str(CLOCK - authored * DAY), subject)
    return ("\0".join(fields) + "\0\n" + "\0".join(paths) + "\0").encode()


def method(i, path, prod="1", role="0"):
    row = [""] * 25
    row[1], row[2], row[3], row[15] = str(i), path + ":1-3 read", prod, role
    return row


class ChangeEvidence(unittest.TestCase):
    def test_timezone_and_cutoffs(self):
        self.assertEqual(CLOCK, 1640995200)
        with self.assertRaises(ValueError):
            epoch("2022-01-01T04:00:00")
        raw = b"".join(event(i, a, "same", ["A.java"], b)
                       for i, (a, b) in enumerate([(30, 40), (31, 30), (31, 31), (730, 729), (731, 732)]))
        stats, docs = filter_history(raw, CLOCK, "ABC-15")
        self.assertEqual((stats["clockSkip"], len(docs)), (3, 2))

    def test_key_and_unicode(self):
        paths = ["A java.java", "ß\n.java"]
        raw = event(1, 120, "[AbC-99] details", paths) + event(2, 60, "", paths)
        stats, docs = filter_history(raw, CLOCK, "ABC-99")
        self.assertEqual(stats["keySkip"], 1)
        self.assertEqual(docs[0][2], paths)
        self.assertEqual(docs[0][1], set())
        with self.assertRaises(AssertionError):
            list(records(raw[:-1]))

    def test_archive(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp, "toy.git")
            subprocess.run(["git", "init", "--quiet", str(path)], check=True)
            def run(*args):
                return subprocess.check_output(["git", "-C", path, "-c", "user.name=probe",
                                                "-c", "user.email=probe@example.invalid", "-c",
                                                "commit.gpgsign=false", *args]).decode().strip()
            for name in ("X.java", "p.txt", "foo 2.java"):
                (path / name).write_text(name)
                run("add", "--", name)
                run("commit", "-qm", "Log " + name)
            pin = {"repo": "toy", "parent": run("rev-parse", "HEAD"), "tree": run("rev-parse", "HEAD^{tree}")}
            rows = list(records(archive(temp, pin, int(run("log", "-1", "--format=%ct")) + 60 * DAY)))
            self.assertEqual([r[-1] for r in rows], [["foo 2.java"], ["X.java"]])

    def test_subject_rotation(self):
        raw = event(1, 55, "JIRA-532 missing delimiter", ["A.java"]) + event(2, 55, "schema", ["B.java"])
        _, docs = filter_history(raw, CLOCK, "ABC-50")
        q = query((["JIRA-532: delimiter"], [], []))
        self.assertNotIn("jira", q)
        v, hits, size = support(docs, q)
        self.assertEqual((hits, size), (1, 1))
        self.assertEqual(v["A.java"][0], v["B.java"][1])
        self.assertGreater(v["A.java"][0], v["B.java"][0])
        self.assertEqual(v["A.java"][2], v["B.java"][2])

    def test_no_history(self):
        v, hits, size = support([], {"delimiter"})
        b, paths, contact, _ = bonuses([method(1, "A")], 1, v)
        self.assertEqual((hits, size, paths, contact), (0, 0, 1, 0))
        self.assertTrue(np.all(b == 0))

    def test_method_eligibility(self):
        rows = [method(1, "A"), method(2, "A"), method(3, "B", "0"), method(4, "A", role="3"),
                method(5, "B"), method("u6", "B")]
        ref = np.array([3, 3, 1, 4, 5, 6])
        v, paths, marked, eligible = bonuses(rows, 5, {"A": [1., 0, 1.], "B": [0, 1., 1.]})
        self.assertEqual(within_file(eligible, ref).tolist(), [2, 2, 0, 0, 1, 0])
        self.assertEqual((paths, marked), (2, 1))
        self.assertTrue(np.all(v[:, [2, 3, 5]] == 0))
        self.assertLess(v[2, 0], v[2, 4])
        scores1 = scores(ref, v)
        self.assertEqual(scores1["archive"][0], scores1["archive"][1])
        self.assertEqual(scores1["rotated"].argmax(), 4)
        self.assertEqual(scores1["archive"].argmax(), 0)
