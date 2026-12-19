import unittest

import numpy as np

from .file_budget import order
from .file_context import (
    availability,
    contrasts,
    coverage,
    methods,
    strengths,
    threshold,
    transfer,
    variants,
)
from .report import by_key, read
from .transfer import rank


class FileContext(unittest.TestCase):
    def test_exact_key_and_channels(self):
        names = [
            "p/F.java:1-1 f",
            "p/F.java:2-2 f",
            "q/F.java:1-1 f",
            "other.java:1-1 g",
        ]
        handoff = {}
        for i, key in enumerate(names):
            v = [0] * 27
            v[0] = int(i != 1)
            v[14 + i] = 0.4 + i
            v[13] = v[18] = v[26] = 100
            handoff[key] = v
        carriers = {names[3]: [0] * 4 + [1], names[1]: [1, 0, 0, 0, 0]}
        scenarios = {names[0]: [0.7, 1, 9], "r/F.java:2-2 f": [1]}
        observed = strengths(names, handoff, carriers, scenarios)
        np.testing.assert_array_equal(observed, [[0.4, 0.7], [0, 0], [1, 0], [1, 0]])
        np.testing.assert_array_equal(
            strengths(names, {}, carriers, {})[:, 0], [0, 0, 0, 1]
        )

    def test_other_method_only(self):
        names = [
            "a/A.java:1",
            "a/A.java:2",
            "a/A.java:3",
            "b/A.java:1",
            "Z.java:1",
            "Z.java:2",
        ]
        x = np.array([[1, 0], [0.5, 1], [1, 0.3], [0.7, 0], [1, 1], [1, 1]])
        ctx = transfer(names, {"Z.java"}, x)
        np.testing.assert_array_equal(
            ctx["peer"], [[1, 1], [1, 0.3], [1, 1], [0, 0], [0, 0], [0, 0]]
        )
        np.testing.assert_array_equal(ctx["self"][-2:], np.zeros((2, 2)))
        np.testing.assert_array_equal(ctx["file"][:3], np.ones((3, 2)))
        scores = variants(np.ones(6), ctx)
        self.assertEqual(list(scores), methods)
        np.testing.assert_allclose(scores["peer_both"], [1.07, 1.0455, 1.07, 1, 1, 1])
        np.testing.assert_allclose(scores["peer_test"], [1.035, 1.0105, 1.035, 1, 1, 1])
        with self.assertRaises(AssertionError):
            transfer(["A.java:1"] * 2, set(), np.zeros((2, 2)))

    def test_ties_and_no_bonus(self):
        for size in (0, 11):
            names = [f"A.java:{i}" for i in range(size)]
            base = np.linspace(0.1, 0.1, size)
            for pred in variants(
                base, transfer(names, set(), np.zeros((size, 2)))
            ).values():
                np.testing.assert_array_equal(pred, base)
                self.assertEqual(rank(pred, np.arange(size) == 0), size)

    def test_first_file_and_multiple_targets(self):
        names = ["X.java:1", "A.java:1", "B.java:2", "B.java:3", "C.java:4"]
        selected = {"X.java"}
        _, extra = order(names, np.array([4, 2, 1, 2, 3]), selected)
        self.assertEqual(extra, ["C.java", "A.java", "B.java"])

        def row(*targets):
            return coverage(
                names, [i in targets for i in range(len(names))], selected, extra
            )

        self.assertIsNone(row()["min_extra"])
        self.assertEqual(row(0, 2)["min_extra"], 0)
        self.assertEqual(row(1, 2)["min_extra"], 2)
        self.assertEqual(row(2, 3)["min_extra"], 3)
        self.assertEqual(row(2, 3)["with_5"], 2)
        self.assertEqual(row(2, 3)["extra_320"], 3)
        rows = [row(), row(0), row(1), row(2), row(4)]
        self.assertEqual(threshold(rows), (4, 3))
        self.assertEqual(threshold(rows[:4]), (4, None))
        self.assertEqual(threshold([row(0)]), (1, 0))
        result = availability(rows)
        self.assertEqual((result["before_cap"], result["at_cap"]), (3, 4))
        self.assertEqual((result["no_candidate"], result["covered_0"]), (1, 1))

    def test_paired_contrasts(self):
        rows = [
            dict(issue=i, **dict.fromkeys(methods, k))
            for i, k in enumerate([10, 11, 0])
        ]
        rows[0]["peer_test"] = 11
        rows[1]["peer_test"] = 10
        rows[1]["self_test"] = 10
        pairs = {
            r["control"]: (r["gained"], r["lost"])
            for r in contrasts(rows)
            if r["model"] == "peer_test"
        }
        self.assertEqual(pairs, {"initialized": (1, 1), "self_test": (0, 1)})

    def test_reference_populations(self):
        for cohort, size in (("past", 313), ("new", 28)):
            old = by_key("file-budget-" + cohort)
            ref = by_key(
                "receivers-development" if cohort == "past" else "receivers-test"
            )
            self.assertEqual(len(old), size)
            for k, r in old.items():
                self.assertEqual(r["initialized"], ref[k]["initialized"])

    def test_published_cap_and_pool(self):
        for cohort in ("past", "new"):
            ref = by_key("file-budget-" + cohort)
            data = by_key("file-context-" + cohort)
            self.assertEqual(ref.keys(), data.keys())
            for key, row in data.items():
                for col in ["eligible", "eligible_in_files", "initialized", "selected"]:
                    self.assertEqual(row[col], ref[key][col])
                first = int(row["min_extra"]) if row["min_extra"] else None
                self.assertEqual(first is None, int(row["eligible"]) == 0)
                self.assertEqual(first == 0, int(row["eligible_in_files"]) > 0)
                for n in (5, 10, 20, 40, 80, 160, 320):
                    self.assertEqual(
                        int(row[f"with_{n}"]) > 0, first is not None and first <= n
                    )
                    if n <= 40:
                        for col in (f"extra_{n}", f"with_{n}"):
                            self.assertEqual(row[col], ref[key][col])
                for method in methods:
                    self.assertEqual(int(row[method]) == 0, first is None)
                    self.assertLessEqual(int(row[method]), int(row["pool"]))
                    if method != "initialized":
                        self.assertLessEqual(
                            int(row[method + "_supported"]), int(row["omitted"])
                        )
                        self.assertLessEqual(
                            int(row[method + "_targets"]),
                            int(row["eligible"]) - int(row["eligible_in_files"]),
                        )
            for summary in read("file-context-coverage"):
                if summary["cohort"] != cohort:
                    continue
                rows = [
                    r
                    for r in data.values()
                    if summary["split"] == "all"
                    or r[summary["split"]] == summary["group"]
                ]
                self.assertEqual(len(rows), int(summary["n"]))
                needed = [int(r["min_extra"]) for r in rows if r["min_extra"]]
                if not summary["min_cap"]:
                    self.assertLess(5 * len(needed), 4 * len(rows))
                    continue
                cap = int(summary["min_cap"])
                self.assertLess(5 * sum(t < cap for t in needed), 4 * len(rows))
                self.assertGreaterEqual(
                    5 * sum(t <= cap for t in needed), 4 * len(rows)
                )

    def test_published_pairs(self):
        cache = {c: read("file-context-" + c) for c in ("past", "new")}
        for summary in read("file-context-summary"):
            rows = [
                r
                for r in cache[summary["cohort"]]
                if summary["split"] == "all" or r[summary["split"]] == summary["group"]
            ]
            self.assertEqual(len(rows), int(summary["n"]))

            def hits(name, rows=rows):
                return {r["issue"] for r in rows if 1 <= int(r[name]) <= 10}

            old, new = hits(summary["control"]), hits(summary["model"])
            self.assertEqual(
                (len(old), len(new), len(new - old), len(old - new)),
                tuple(int(summary[k]) for k in ("baseline", "top10", "gained", "lost")),
            )
