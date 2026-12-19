"""Small independent checks on log capture, graph window controls and file ties."""

import itertools
import re
import unittest
from collections import Counter
from statistics import mean

from capture import observed
from chance import conditional, miss
from window_stats import treatments, verify_case


class Fixture:
    LEVEL = re.compile(r"\b(?:ERROR|FATAL|WARN|INFO)\b")
    CLOCK = re.compile(r"\b\d\d:\d\d:\d\d\b")
    FRAME = re.compile(r"\bat [^ ]+\([^()]*\.java:\d+\)")

    @classmethod
    def lines(cls, text):
        for line in text.splitlines():
            if (
                cls.LEVEL.search(line[:180])
                and cls.CLOCK.search(line[:180])
                and not cls.FRAME.search(line)
            ):
                yield line[:2000]


class CaptureTests(unittest.TestCase):
    def test_repeated_timestamps_and_stack(self):
        text = "10:20:30 INFO before\n10:20:30 ERROR fail\n at a.C.m(C.java:8)\n ... 2 more\n10:20:30 INFO after"
        info, lines = observed(text, Fixture)
        self.assertEqual(info["logs"], 3)
        self.assertEqual(info["frame_bracket"], 1)
        self.assertEqual(info["clock_bracket"], 1)
        self.assertEqual(info["compressed"], 1)
        self.assertEqual(len(lines["prefix"]), 2)
        self.assertEqual(len(lines["error"]), 1)

    def test_long_lines_and_no_error(self):
        info, lines = observed(
            "10:20:30 WARN " + "x" * 2100 + "\n" + " " * 190 + "11:20:30 ERROR hidden",
            Fixture,
        )
        self.assertEqual(info["late"], 1)
        self.assertEqual(info["clipped"], 1)
        self.assertFalse(lines["error"])
        self.assertEqual(lines["template"], lines["prefix"])
        self.assertEqual(
            len(lines["uncut"][0]) - len(lines["template"][0]), info["removed"]
        )

    def test_fixed_prior_with_empty_graph(self):
        ref = {
            "issue": "demo",
            "repo": "repo",
            "pool": 2,
            "mapped": 1,
            "initialized": 2,
            "distance": 1,
            "receiver_targets": 1,
            "log_targets": 0,
        }
        data = {pair: (0, {}) for pair in treatments}
        data["template", 1] = (1, {2: 1})
        rows = [["", 1, "a", 1, "0.1", -1], ["", 2, "b", 1, "0.05", 1]]
        result = verify_case(rows, {"prior_receiver": 5}, {"b"}, ref, data)
        self.assertEqual(len(result), 11)
        self.assertEqual(sum(r["distance"] == 1 for r in result), 1)


class ChanceTests(unittest.TestCase):
    def test_exhaustive_file_tie(self):
        files = {
            "a": ["a1", "a2", "a3", "a4"],
            "b": ["b1", "b2", "b3"],
            "c": ["c1", "c2"],
        }
        targets = {"a1", "b2", "c2"}
        ahead = Counter("ac")
        boundary = "aabbbc"
        sizes = Counter({k: len(v) for k, v in files.items()})
        for free in range(7):
            p = []
            for items in itertools.combinations(boundary, free):
                counts = ahead + Counter(items)
                choices = [
                    list(itertools.combinations(v, counts[k])) for k, v in files.items()
                ]
                p.append(
                    mean(
                        bool(targets.intersection(sum(groups, ())))
                        for groups in itertools.product(*choices)
                    )
                )
            self.assertAlmostEqual(
                conditional(sizes, Counter("abc"), ahead, Counter(boundary), free),
                mean(p),
            )

    def test_no_candidates_or_no_label(self):
        self.assertEqual(miss(0, 0, 0), 1)
        self.assertEqual(miss(7, 0, 7), 1)
        self.assertEqual(miss(7, 3, 7), 0)
        self.assertEqual(conditional(Counter(), Counter(), Counter(), Counter(), 0), 0)
