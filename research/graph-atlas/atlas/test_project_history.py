import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from .project_history import commits, day, evaluate, history, scores, spans


class HistoryTests(unittest.TestCase):
    def test_calendar(self):
        def event(sha, stamp):
            return (
                b"\x01"
                + sha * 40
                + b" "
                + str(stamp).encode()
                + b"\0\nRoot.java\0Other.java\0"
            )

        t = 1500000000
        data = (
            event(b"0", t)
            + event(b"1", t + 1)
            + event(b"2", t - 1)
            + event(b"3", t - 365 * day)
            + event(b"4", t - 366 * day)
        )
        self.assertEqual(
            list(commits(data, t)),
            [(age, {"Root.java", "Other.java"}) for age in (1, 365 * day)],
        )
        with self.assertRaises(AssertionError):
            list(commits(data + event(b"1", t - 1), t))

    def test_old_lines(self):
        data = b"diff --git a/A.java b/A.java\n@@ -0,0 +1,2 @@\n@@ -3 +5,0 @@\ndiff --git a/B.java b/B.java\n@@ -2 +2 @@\n"
        self.assertEqual(spans(data, {b"A.java"}), ({"A.java": [(1, 2)]}, 0))

    def test_isolation(self):
        rows = [
            ("A.java:1-4 f", 1, 1, 1),
            ("B.java:2-4 m", 1, 0, 0),
            ("B.java:5-7 g", 1, 0, 0),
            ("T.java:5-6 h", 0, 0, 0),
        ]
        changes = [(1, {"A.java", "B.java", "T.java"})]
        ranges = {"B.java": [(1, 2)]}
        base, seen, n = scores(rows, changes, ranges)
        self.assertEqual(seen, [(0, 0, 0), (1, 1, 1), (1, 1, 0), (0, 0, 0)])
        self.assertEqual(n, 1)
        self.assertGreater(base["history"][1], base["history"][2])
        for i in (1, 2):
            ref = {"issue": "demo", "pool": 4, "mapped": 1, "initialized": 4}
            r = evaluate(rows, {rows[i][0]}, (changes, ranges, 1, 0, 1), ref)
            self.assertEqual(r["joint"], 3)
            self.assertEqual(scores(rows, changes, ranges)[0], base)
        self.assertEqual(scores(rows, [(0, {"B.java"})], {})[1][1], (1, 0, 0))

    def test_pre_report_git(self):
        t = 1500000000
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)

            def run(*args, age=0):
                env = dict(
                    os.environ,
                    GIT_AUTHOR_DATE=f"@{t - age * day} +0000",
                    GIT_COMMITTER_DATE=f"@{t - age * day} +0000",
                )
                return subprocess.check_output(
                    [
                        "git",
                        "-C",
                        tmp,
                        "-c",
                        "user.name=Test",
                        "-c",
                        "user.email=test@example.invalid",
                        "-c",
                        "commit.gpgSign=false",
                        "-c",
                        "core.hooksPath=/dev/null",
                        *args,
                    ],
                    env=env,
                )

            run("init", "-q")
            for age in (400, 20, -1):
                for name in ["B.java"] if age < 0 else ["A.java", "B.java"]:
                    (repo / name).write_text(f"class C {{ int x={age}; }}\n")
                run("add", ".")
                run("commit", "-qm", "test", age=age)
                if age == 20:
                    at = run("rev-parse", "HEAD").decode().strip()
            row = {
                "report_epoch": t,
                "report_ancestor": at,
                "ancestor_epoch": t - 20 * day,
            }
            changes, ranges, stable, unsupported, window = history(
                repo, row, run("rev-parse", "HEAD").decode().strip()
            )
            self.assertEqual(changes, [(20 * day, {"A.java", "B.java"})])
            self.assertEqual(
                (ranges, stable, unsupported, window), ({"A.java": [(1, 1)]}, 1, 0, 1)
            )
            with self.assertRaises(AssertionError):
                history(repo, dict(row, report_ancestor="0" * 40), "HEAD")


if __name__ == "__main__":
    unittest.main()
