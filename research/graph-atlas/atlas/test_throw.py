"""Controls for the retrospective direct-throw observation. Run after building the helper."""

import hashlib
import os
import unittest
from unittest.mock import patch

from .throw_score import classify, promoted, result


class ThrowTests(unittest.TestCase):
    def test_conflicting_resolved_type(self):
        self.assertEqual(classify("foo.E", "E", "bar.E"), "contradiction")
        self.assertEqual(classify("foo.E", "E", ""), "fallback")
        self.assertEqual(classify("foo.E", "Other", ""), "unresolved_other")
        self.assertEqual(classify("foo.Outer$E", "E", "foo.Outer$E"), "exact")

    def test_modes(self):
        rows = [
            {"id": i, "role": r, "status": s}
            for i, r, s in (
                ("1", "bare", "exact"),
                ("2", "cause", "fallback"),
                ("3", "suppressed", "exact"),
                ("4", "cause", "exact"),
                ("5", "cause", "exact"),
                ("6", "bare", "contradiction"),
            )
        ]
        prod = {"1", "2", "3", "4", "6"}
        self.assertEqual(promoted(rows, prod, "exact"), {"1", "4"})
        self.assertEqual(promoted(rows, prod, "fallback"), {"1", "2", "4"})
        self.assertEqual(promoted(rows, prod, "cause_exact"), {"4"})
        self.assertEqual(promoted(rows, prod, "cause_fallback"), {"2", "4"})

    def test_worst_tie(self):
        scores = {i: float(9 - i if i <= 9 else 0) for i in range(12)}
        ref = result(scores, {11}, set())
        self.assertEqual((ref["first"], ref["last"], ref["rank"]), (10, 12, 12))
        self.assertEqual(result(scores, {11}, {10, 11})["rank"], 2)
        self.assertEqual(result(scores, {1, 11}, {7, 11})["rank"], 2)

    def test_compiler(self):
        from whole.worker import Worker

        from .throw_observe import classes, inspect

        worker = Worker(heap=384, cpus=1)
        sample = rb"""class A {
          String message = "ok";
          void one() { throw new RuntimeException(" \t o" + "k\nsecond"); }
          void two() { throw new AbsentException("ok"); }
          void three() { throw new RuntimeException(message); }
          void four() { throw new RuntimeException("unrelated", new RuntimeException("ok")); }
          void five() { throw factory("ok"); }
          Runnable r=() -> { throw new RuntimeException("ok"); };
          void outer() { class Local { void inner() {throw new java.lang.IllegalStateException("ok");} } }
        }"""
        digest = hashlib.sha256(b"ok").hexdigest()
        with patch.dict(os.environ, WHOLE_CLASSES=str(classes)):
            try:
                obs = inspect(worker, {"A.java": sample}, lambda _: True, [digest])
                empty = inspect(worker, {"A.java": sample}, lambda _: True, [])
            finally:
                worker.close()
        self.assertEqual([s["id"] for s in obs["sites"]], ["1", "2", "0", "7"])
        self.assertEqual(
            [s["resolved"] for s in obs["sites"]],
            [
                "java.lang.RuntimeException",
                "",
                "java.lang.RuntimeException",
                "java.lang.IllegalStateException",
            ],
        )
        self.assertEqual(obs["sites"][1]["constructor"], "0")
        self.assertEqual(obs["stats"]["literal"], 5)
        self.assertEqual(empty["sites"], [])
        self.assertEqual(empty["order"], obs["order"])
        self.assertNotIn("attributed", empty["stats"])


if __name__ == "__main__":
    unittest.main()
