"""Offline regression checks. Optional evaluator smoke test on an isolated copy."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from corpus import CASES, A, B, C, D, G, body
from corpus import check, summary
from java_labels import map_sources
from projection import prepare, project

HERE = Path(__file__).resolve().parent
BASE = "f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8"
METRICS = "9efb840aee18f47cc98f0e95c872721f1dec8aebea42edd625f9c3d6a279ded1"


def fixture(name):
    return next(c for c in CASES if c.name == name).run()


def human(report, *sets):
    return dict(source="synthetic author", contract="synthetic test",
                snapshot=report["snapshot"], minima=list(sets))


def assert_partition(test, report):
    u = report["unmatched"]
    for side, categories in (("before", ["removed"]), ("after", ["inserted", "overload"])):
        ids = [row["id"] for row in report["declarations"][side]]
        test.assertEqual(len(ids), len(set(ids)))
        assigned = [row[side] for row in report["matched"] + u["moved"]]
        assigned.extend(row["id"] for row in u["ambiguous"] if row["side"] == side)
        for k in categories:
            assigned.extend(u[k])
        test.assertEqual(Counter(ids), Counter(assigned))
    matches = {r["before"] for r in report["matched"]}
    for kind in ("direct", "insertion_only"):
        test.assertTrue(set(report["candidates"][kind]) <= matches)
    test.assertIsNone(report["causal_evidence"])


class Gold(unittest.TestCase):
    def test_gold_and_partition(self):
        for case in CASES:
            with self.subTest(case=case.name):
                report = case.run()
                check(case, report)
                assert_partition(self, report)
                self.assertEqual(report, case.run())

    def test_summary(self):
        self.assertEqual(summary(), json.loads((HERE / "synthetic.json").read_text()))

    def test_anchors_and_spans(self):
        result = fixture("insert_same_line")
        h, = result["matched"][0]["token_edits"]
        self.assertEqual(h["before"], [1, 1])
        self.assertEqual(h["before_anchors"], [[2, 7, 2, 8], [2, 8, 2, 14]])
        self.assertEqual(h["after_span"], [2, 8, 2, 15])
        line, = result["files"][0]["line_edits"]
        self.assertEqual(line, dict(op="replace", before=[1, 2], after=[1, 2]))
        self.assertEqual(result["declarations"]["before"][0]["span"], [2, 0, 2, 18])

    def test_body_change_behind_unchanged_signature(self):
        mapping = fixture("changed_peer")
        decls = mapping["declarations"]["before"]
        self.assertEqual(decls[1]["declared"], ("Boolean",))
        self.assertEqual(decls[1]["erased"], ("java.lang.Boolean",))
        self.assertEqual([decls[1]["id"]], mapping["candidates"]["direct"])

    def test_parse_failure_blocks_every_policy(self):
        report = fixture("partial_parse")
        for policy in ("reviewed", "direct", "anchored", "partial"):
            self.assertEqual(project(report, policy), ("parse_error", []))

    def test_order_and_masking(self):
        old = {"B.java": "class B{}", "C.java": body(A)}
        new = {"C.java": body(D), "B.java": "class B{}"}
        self.assertEqual(map_sources(old, new),
                         map_sources(dict(reversed(old.items())), dict(reversed(new.items()))))
        r = map_sources({"C.java": body('String s(){return "//";}')},
                        {"C.java": body('String s(){return "/*";}')})
        self.assertEqual(r["state"], "direct")

    def test_declaration_only_not_assigned(self):
        old = {"C.java": "interface C { void f(int i); }"}
        new = {"C.java": "interface C { default void f(int i){hi();} }"}
        self.assertEqual(map_sources(old, new)["state"], "unknown")

    def test_no_drop_of_second_target(self):
        r = fixture("two_roles")
        self.assertEqual(project(r, "direct"), ("needs_gap_review", []))
        self.assertEqual(len(project(r, "anchored")[1][0]), 2)
        r = fixture("adapter_and_new")
        self.assertFalse(project(r, "anchored")[1])
        self.assertEqual(len(project(r, "partial")[1][0]), 1)


class Contracts(unittest.TestCase):
    def setUp(self):
        self.r = fixture("adapter_and_new")
        self.adapter = "before:" + self.r["candidates"]["direct"][0]
        self.new = "after:" + self.r["unmatched"]["overload"][0]

    def test_no_implicit_cause_or_post_transfer(self):
        self.assertEqual(project(self.r), ("unknown", []))
        for group in ([self.new], [self.adapter, self.new]):
            self.assertEqual(project(self.r, review=human(self.r, group)), ("outside_old_pool", []))

    def test_alternatives(self):
        status, groups = project(self.r, review=human(self.r, [self.adapter], [self.new]))
        self.assertEqual(status, "mixed")
        self.assertEqual(groups, [[self.adapter.removeprefix("before:")]])

    def test_bad_labels(self):
        for bad in ([], [[]], [["before:missing"]], [[self.adapter, self.adapter]],
                    [[self.adapter], [self.new, self.adapter]],
                    [["after:" + self.r["matched"][0]["after"]]]):
            with self.assertRaises(ValueError):
                project(self.r, review=human(self.r, *bad))
        with self.assertRaises(ValueError):
            project(fixture("substitute"), review=human(self.r, [self.adapter]))
        with self.assertRaises(ValueError):
            project(self.r, "partial", review=human(self.r, [self.adapter]))

    def test_reject_post_predictions(self):
        with self.assertRaises(ValueError):
            prepare({"x": dict(mapping=self.r, prediction=[self.new[6:]])}, "reviewed")


class Integration(unittest.TestCase):
    def test_cli_map(self):
        with tempfile.TemporaryDirectory() as temp:
            dirs = [Path(temp) / p for p in ("old", "new")]
            for d, src in zip(dirs, (A, G)):
                d.mkdir()
                (d / "C.java").write_text(body(src))
            result = subprocess.check_output([sys.executable, HERE / "java_labels.py", *dirs])
            self.assertEqual(json.loads(result), json.loads(json.dumps(fixture("insert_same_line"))))

    def test_patch_and_metrics(self):
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp)
            path = dest / "eval/metrics.py"
            path.parent.mkdir()
            data = subprocess.check_output(["git", "show", BASE+":eval/metrics.py"], cwd=HERE)
            self.assertEqual(hashlib.sha256(data).hexdigest(), METRICS)
            path.write_bytes(data)
            subprocess.run(["git", "apply", HERE / "integration.patch"], cwd=dest, check=True)
            r = map_sources({"C.java": body(A+B+C)}, {"C.java": body(D+B+C)})
            a, b, c = [d["id"] for d in r["declarations"]["before"]]
            review = human(r, ["before:"+a, "before:"+b], ["before:"+a, "before:"+c])
            case = {"C.java": body(A), "c.java": "class c {\n"+A+"\n}"}
            different = map_sources(case, case)
            upper, lower = [d["id"] for d in different["declarations"]["before"]]
            self.assertEqual(upper.lower(), lower.lower())
            x = fixture("overload")
            outside = human(x, ["after:"+x["unmatched"]["overload"][0]])
            batch = {"multiple": dict(mapping=r, prediction=[a, b], review=review),
                     "unknown": dict(mapping=r, prediction=[]),
                     "unavailable": dict(mapping=x, prediction=[], review=outside),
                     "case": dict(mapping=different, prediction=[lower],
                                  review=human(different, ["before:"+upper]))}
            input_path = dest / "input.json"
            input_path.write_text(json.dumps(batch))
            view = subprocess.check_output([sys.executable, HERE / "projection.py", input_path])
            prepared = dest / "view.json"
            prepared.write_bytes(view)
            cmd = [sys.executable, path, "--java-labels", prepared, "--ks", "1,2"]
            report = json.loads(subprocess.check_output(cmd))
            self.assertEqual((report["submitted"], report["aggregate"]["bug_count"]), (4, 2))
            self.assertEqual(report["status"]["unavailable"], "outside_old_pool")
            self.assertFalse(report["per_bug"]["case"]["hit@1"])
            row = report["per_bug"]["multiple"]
            self.assertTrue(row["hit@1"])
            self.assertFalse(row["sufficient@1"])
            self.assertTrue(row["sufficient@2"])
            self.assertFalse(row["all@2"])
            self.assertEqual(row["recall@2"], 2/3)
            self.assertEqual(report["aggregate"]["sufficient@2"], 0.5)
            prepared.write_text(json.dumps(prepare({"x": batch["unknown"]}, "reviewed")))
            self.assertEqual(json.loads(subprocess.check_output(cmd))["aggregate"], {"bug_count": 0})
            # The legacy format and its original case-folding semantics still work.
            input_path.write_text(json.dumps({"a": dict(prediction=["A"], ground_truth=["a"])}))
            subprocess.run([sys.executable, path, "--input", input_path, "--output", prepared],
                           check=True, capture_output=True)
            self.assertEqual(json.loads(prepared.read_text())["aggregate"]["mrr"], 1)


if __name__ == "__main__":
    unittest.main()
