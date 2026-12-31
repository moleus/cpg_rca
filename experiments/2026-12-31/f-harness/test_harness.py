"""Offline regression and adversarial data-quality tests. No external repositories."""
import copy
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from common import HERE, Reader, decode, git, read_rows, validate
from evaluate import annotations, interval, score, summarize, targets, verify
from make_demo import build, commit, method_id
from rank import Index, run, tie, vet


def by_case(rows):
    return {r["case_id"]: r for r in rows}


class TestHarness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name) / "dataset"
        build(cls.root)
        cls.source = cls.root/"blind"/"source"
        cls.full = cls.root/"evaluation"/"history"
        cls.q = by_case(read_rows(cls.root/"blind"/"manifest.jsonl", "query"))
        cls.l = by_case(read_rows(cls.root/"evaluation"/"labels.jsonl", "labels"))
        cls.parser = cls.enterClassContext(Reader())
        cls.ranks = run(cls.q.values(), cls.source, cls.parser)
        cls.rows = score(cls.q.values(), cls.ranks, cls.l.values(), cls.full, cls.parser)
        cls.out = by_case(cls.rows)

    def rejected(self, pattern, case="echo", source=None, **edits):
        data = copy.deepcopy(self.q)
        data[case].update(edits)
        with self.assertRaisesRegex(ValueError, pattern):
            vet(data.values(), source or self.source)

    def label_error(self, pattern, case, label):
        with self.assertRaisesRegex(ValueError, pattern):
            targets(self.q[case], label, self.full/self.q[case]["repo"], self.parser)

    def test_future_commit_even_if_manifest_lies(self):
        self.rejected("future commit", source=self.full, source_sha=self.l["echo"]["fixes"][0]["sha"])

    def test_late_report_or_source_capture(self):
        for field in ("reported_at", "source_available_at"):
            self.rejected("future input", **{field: "2024-02-01T09:00:01Z"})

    def test_wrong_period_and_repo_overlap(self):
        self.rejected("wrong period", split="dev")
        self.rejected("overlapping family", family="primer")
        self.rejected("overlapping repo", repo="primer")

    def test_cloned_source_under_distinct_name(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work) / "sources"
            shutil.copytree(self.source, root)
            shutil.copytree(self.source/"primer", root/"renamed")
            self.rejected("shared tree", repo="renamed", source=root,
                          family="renamed", source_sha=self.q["open"]["source_sha"])

    def test_alias_chain_and_cluster_overlap(self):
        self.rejected("overlapping IDs", aliases=["new", "primer-open"])
        self.rejected("overlapping IDs", cluster="open")
        self.rejected("overlapping IDs", case_id="open")

    def test_text_duplicates_across_time(self):
        self.rejected("duplicate text", title="DECODE ... HEADER mismatch", body="Archive member!")
        data = copy.deepcopy(self.q)
        msg = "one two three four five six seven eight nine ten"
        data["open"].update(title=msg, body="")
        data["echo"].update(title=msg, body="eleven")
        with self.assertRaisesRegex(ValueError, "near duplicate"):
            vet(data.values(), self.source)

    def test_inputs_reject_label_fields_or_duplicate_json_keys(self):
        self.rejected("invalid query", cause_method="secret")
        self.rejected("invalid query", fix_sha="0" * 40)
        self.rejected("invalid query", repo="../other")
        with self.assertRaisesRegex(ValueError, "duplicate JSON"):
            decode('{"a":1,"a":2}')

    def test_source_has_no_fix_objects_and_blind_bundle_runs_alone(self):
        for case, label in self.l.items():
            repo = self.source/self.q[case]["repo"]
            for fix in label["fixes"]:
                with self.assertRaises(ValueError):
                    git(repo, "cat-file", "-e", fix["sha"])
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            for name in ("Methods.java", "rank.py", "common.py", "protocol.json",
                         "PROTOCOL.md", "protocol.sha256", "schema.json"):
                shutil.copyfile(HERE/name, folder/name)
            shutil.copytree(self.root/"blind", folder/"blind")
            subprocess.run([sys.executable, "rank.py", "blind/manifest.jsonl", "blind/source", "r.jsonl"],
                           env=dict(os.environ, PYTHONHASHSEED="4321"), cwd=folder,
                           check=True, stdout=subprocess.PIPE)
            self.assertEqual(list(read_rows(folder/"r.jsonl", "ranking")), self.ranks)

    def test_no_late_dev_labels_or_prequery_fix(self):
        label = dict(self.l["open"], adjudicated_at="2024-01-01T00:00:00Z")
        self.label_error("late dev labels", "open", label)
        label = copy.deepcopy(self.l["echo"])
        label["fixes"][0]["sha"] = self.q["echo"]["source_sha"]
        self.label_error("bad fix chronology", "echo", label)

    def test_unrelated_fix_lineage_rejected(self):
        with tempfile.TemporaryDirectory() as work:
            repo = Path(work)/"alpha"
            shutil.copytree(self.full/"alpha", repo)
            other = commit(repo, "alpha", {"foo": "return 2;"}, "2024-03-04T00:00:00Z")
            unrelated = commit(repo, "alpha", {"foo": "return 3;"}, "2024-03-05T00:00:00Z", other)
            label = copy.deepcopy(self.l["echo"])
            label["fixes"][0]["sha"] = unrelated
            with self.assertRaisesRegex(ValueError, "Git check failed"):
                targets(self.q["echo"], label, repo, self.parser)

    def test_source_mapping_and_rename(self):
        self.assertEqual(self.out["pond"]["targets"], [method_id("beta", "bronzeTimestamp")])
        self.assertEqual(self.out["pond"]["text_rank"], 1)
        label = copy.deepcopy(self.l["pond"])
        change = label["fixes"][0]["changes"][0]
        change["before"] = change["after"]
        self.label_error("absent in query source", "pond", label)
        change["before"] = method_id("beta", "bronzeTimestamp")
        change["after"] = method_id("beta", "missing")
        self.label_error("absent in fix", "pond", label)

    def test_unchanged_method_is_not_a_correction(self):
        label = copy.deepcopy(self.l["echo"])
        other = method_id("alpha", "cedarIndex")
        label["fixes"][0]["changes"][0].update(before=other, after=other)
        self.label_error("unchanged method", "echo", label)

    def test_no_credit_for_touched_only_or_missing_or_new(self):
        self.assertEqual(self.out["reef"]["status"], "no_cause")
        self.assertEqual(self.out["moss"]["status"], "missing_labels")
        self.assertEqual(self.out["oak"]["status"], "absent_in_source")
        self.assertEqual(self.out["fern"]["targets"], [method_id("beta", "violetBurstSeal")])
        self.assertEqual(self.out["fern"]["text_rank"], 10)

    def test_two_corrections_one_observation(self):
        self.assertEqual(len(self.l["lake"]["fixes"]), 2)
        self.assertEqual(len(self.out["lake"]["targets"]), 2)
        self.assertEqual(sum(r["case_id"] == "lake" for r in self.rows), 1)
        self.assertEqual(self.out["lake"]["text_rank"], 1)

    def test_labels_unknown_case_duplicate_case_and_shared_fix(self):
        label = self.l["echo"]
        with self.assertRaisesRegex(ValueError, "unknown label"):
            annotations([dict(label, case_id="unknown")], self.q)
        with self.assertRaisesRegex(ValueError, "duplicate labels"):
            annotations([label, label], self.q)
        with self.assertRaisesRegex(ValueError, "overlapping fix"):
            annotations([label, dict(label, case_id="clay")], self.q)

    def test_rankings_same_pool_both_complete_and_input_order_independent(self):
        self.assertEqual(run(list(reversed(self.q.values())), self.source, self.parser), self.ranks)
        for ranking in self.ranks:
            n = min(20, ranking["corpus_size"])
            self.assertEqual(len({m["id"] for m in ranking["pool"]}), n)
            for field in ("text_rank", "graph_rank"):
                self.assertEqual(sorted(m[field] for m in ranking["pool"]), list(range(1, n+1)))

    def test_ties_at_budget_cutoff_independent_of_method_order(self):
        case = self.q["wind"]
        snap = self.parser.snapshot(self.source/"gamma", case["source_sha"])
        expected = sorted((k for k in snap if "satinTrace" in k), key=lambda k: tie("wind", k))[:20]
        for keys in (list(snap), list(reversed(snap))):
            ranking = Index({k: snap[k] for k in keys}).rank(case)
            self.assertEqual([m["id"] for m in ranking["pool"]], expected)

    def test_ambiguous_overloads_and_nested_types(self):
        code = b"""package x; class A { void start(){f(0);this.ok();} void f(int n){}
                   void f(String n){} void ok(){} class B {void ok(){}} }"""
        methods = self.parser.parse("A.java", code)
        edges = Index({m.key:m for m in methods}).edges
        self.assertIn("A.java::x.A$B#ok()", edges)
        self.assertEqual(edges["A.java::x.A#start()"], {"A.java::x.A#ok()"})
        with self.assertRaisesRegex(ValueError, "Java parse error"):
            self.parser.parse("Bad.java", b"class Bad { void x(")

    def test_ranking_tamper(self):
        saved = copy.deepcopy(self.ranks)
        saved[0]["pool"][0]["graph"] += 1
        with self.assertRaisesRegex(ValueError, "blind ranking mismatch"):
            verify(self.q.values(), self.source, saved, self.parser)

    def test_positive_negative_and_pool_miss(self):
        for case, t, g in (("echo",13,2), ("fern",10,11), ("wind",None,None)):
            row = self.out[case]
            self.assertEqual((row["text_rank"], row["graph_rank"]), (t,g))
        self.assertEqual(self.out["wind"]["status"], "outside_pool")

    def test_denominators_and_project_bootstrap(self):
        summary = summarize(self.rows)
        self.assertEqual((summary["registered"], summary["labeled"], summary["localizable"]), (10,9,7))
        self.assertAlmostEqual(summary["pool_coverage_pct"], 600/7, places=4)
        top = summary["top"]["10"]
        self.assertEqual(top["paired"], dict(both=4, graph_only=1, text_only=1, neither=1))
        self.assertEqual(top["delta_pp"], 0)
        self.assertEqual(top["cluster_ci95_pp"], [-50.,50.])
        self.assertIsNone(interval({"one":[1,1]}))
        self.assertEqual(interval({"x":[1,1],"y":[1]}), [100.,100.])
        self.assertEqual(summary, summarize(list(reversed(self.rows))))

    def test_no_eligible_cases_no_accuracy(self):
        summary = summarize([self.out["moss"], self.out["oak"]])
        self.assertIsNone(summary["pool_coverage_pct"])
        self.assertIsNone(summary["top"]["10"]["delta_pp"])
        self.assertIsNone(summary["top"]["10"]["cluster_ci95_pp"])

    def test_schema_for_outputs(self):
        for item in self.ranks + self.rows:
            validate(item, item["kind"])


if __name__ == "__main__":
    unittest.main()
