"""Mechanism and data checks. The fictional source and test files stay inert."""

import ast
import csv
import io
import re
import unittest
from pathlib import Path
from unittest.mock import patch

import experiment
from cases import CASES, INTENT
from retrieve import Index, K, KEEP, artifacts, links, methods, tokens
from snapshot import SOURCE, documented, snapshot


class ProvenanceTests(unittest.TestCase):
    def test_snapshot_matches_evaluation_manifest(self):
        index = experiment.make_index("base", "strict")
        experiment.audit(index)
        self.assertEqual(len(index.tie), 54)
        self.assertEqual(len(index.edges), 32)
        self.assertEqual(len(CASES), 24)
        self.assertEqual(len({t for t, *_ in CASES} - set(INTENT.values())), 4)
        self.assertTrue(all(v in index.edges[k] for k, v in INTENT.items()))
        self.assertEqual(index.edges["tests", "test_newsletter_deduplicates_mailboxes"],
                         {"Alerts.apply", "Alerts.recipients"})

    def test_no_direct_symbol_or_copied_query(self):
        index = experiment.make_index("base", "strict")
        names = {m.split(".")[-1].lower().replace("_", " ") for m in index.tie}
        texts = [" ".join(tokens(e.text)) for e in artifacts(snapshot("base")[1])]
        for _, _, *queries in CASES:
            for q in queries:
                normalized = " ".join(re.findall(r"[a-z0-9]+", q.lower()))
                self.assertFalse(any(f" {n} " in f" {normalized} " for n in names))
                self.assertFalse(any(" ".join(tokens(q)) in t for t in texts))

    def test_query_and_label_replacement_cannot_change_index(self):
        query = "guest booking"
        original = experiment.make_index("mixed", "strict")
        with patch.object(experiment, "CASES", ()), patch.object(experiment, "INTENT", {}):
            changed = experiment.make_index("mixed", "strict")
            self.assertEqual(changed.edges, original.edges)
            self.assertEqual(changed.source.postings, original.source.postings)
            self.assertEqual(changed.extra.postings, original.extra.postings)
            self.assertEqual(original.search(query), changed.search(query))

    def test_no_execution_or_expected_values_in_search_fields(self):
        source = "raise RuntimeError('inert')\nclass A:\n    def move(self): pass"
        tests = """raise RuntimeError('inert')
def test_small_box():
    assert A().move() == "fixturevalue"
"""
        index = Index(source, {"tests": tests, "api": "- Public entry via `A.move`."})
        self.assertEqual(set(index.extra.postings), {"small", "box", "public", "entry"})
        self.assertEqual(index.edges["tests", "test_small_box"], {"A.move"})

    def test_documented_adds_only_docstrings(self):
        tree = ast.parse(documented(SOURCE))
        for cls in tree.body:
            for fn in cls.body:
                self.assertTrue(ast.get_docstring(fn))
                fn.body.pop(0)
        self.assertEqual(ast.dump(ast.parse(SOURCE)), ast.dump(tree))

    def test_controls_preserve_source_and_artifact_lexicon(self):
        before = experiment.make_index("base", "strict")
        for condition in [*experiment.EDITS, "mixed"]:
            after = experiment.make_index(condition, "strict")
            self.assertEqual(before.extra.postings, after.extra.postings)
            self.assertEqual(before.source.postings, after.source.postings)
            self.assertEqual(sum(v != after.edges[k] for k, v in before.edges.items()),
                             18 if condition == "mixed" else 6)


class MechanismTests(unittest.TestCase):
    def test_duplicate_unqualified_and_stale_symbols(self):
        files = {"api": "- A `select`\n- B `Old.select`\n- C `Stay.select` [retired]"
                        "\n- D `Stay.select`\n- E `collides`"}
        entries = list(artifacts(files))
        naive = links(entries, methods(SOURCE), False)
        safe = links(entries, methods(SOURCE), True)
        self.assertGreater(len(naive["api", 0]), 1)
        self.assertFalse(safe["api", 0])
        self.assertFalse(naive["api", 1])
        self.assertFalse(safe["api", 1])
        self.assertFalse(safe["api", 2])
        self.assertEqual(safe["api", 3], {"Stay.select"})
        self.assertEqual(safe["api", 4], {"Stay.collides"})

    def test_minimum_distinct_terms_and_no_duplicate_boost(self):
        files = {"api": "- Brown box `Stay.select` `Stay.select`"}
        index = Index(SOURCE, files, overlap=2)
        self.assertEqual(index.search("brown brown").traversals, 0)
        self.assertEqual(index.search("brown box").traversals, 1)
        self.assertEqual(index.search("brown box").ranked[0], "Stay.select")

    def test_padding_is_identified(self):
        result = Index(SOURCE).search("zzzz")
        self.assertFalse(result.supported)
        self.assertEqual(len(result.ranked), K)
        self.assertEqual(len(set(result.ranked)), K)

    def test_order_does_not_change_results(self):
        source, files = snapshot("ambiguous")
        reverse = "\n".join(ast.unparse(cls) for cls in reversed(ast.parse(source).body))
        first = Index(source, files, guard=False)
        last = Index(reverse, dict(reversed(list(files.items()))), guard=False)
        for _, _, *queries in CASES:
            for q in queries:
                self.assertEqual(first.search(q), last.search(q))

    def test_pool_and_ranking_at_fixed_budget(self):
        for condition in experiment.CONDITIONS:
            plain = experiment.make_index(condition, "plain")
            strict = experiment.make_index(condition, "strict")
            for _, _, *queries in CASES:
                for q in queries:
                    before = plain.search(q).ranked
                    after = strict.search(q).ranked
                    self.assertEqual(len(set(after)), K)
                    self.assertTrue(set(before[:KEEP]) <= set(after))
                    self.assertEqual(set(before), set(strict.search(q, expand=False).ranked))
                    self.assertEqual(set(after), set(strict.search(q, rerank=False).ranked))

    def test_stale_live_link_can_invert_a_correct_answer(self):
        first = experiment.make_index("documented_mixed", "plain")
        second = experiment.make_index("documented_mixed", "strict")
        for target, wrong in [("Search.select", "Search.facets"),
                              ("Schedule.decode", "Schedule.offset")]:
            q = next(q for m, _, q, _ in CASES if m == target)
            self.assertEqual(first.search(q).ranked[0], target)
            self.assertEqual(second.search(q).ranked[:2], (wrong, target))

    def test_regenerate_aggregate_and_conservation(self):
        output = io.StringIO()
        data = list(experiment.evaluate())
        writer = csv.DictWriter(output, fieldnames=data[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)
        self.assertEqual(output.getvalue(), Path(__file__).with_name("metrics.csv").read_text())
        baseline = {(r["condition"], r["subset"]): r for r in data if r["mode"] == "plain"}
        for r in data:
            ref = baseline[r["condition"], r["subset"]]
            self.assertEqual(r["hit5"] - ref["hit5"], r["new_hit5"] - r["lost_hit5"])
            self.assertEqual(r["hit1"] - ref["hit1"], r["gained1"] - r["lost1"])
            self.assertEqual(r["added_slots"], r["new_hit5"] + r["wrong_added"])
            self.assertLessEqual(r["hit1"], r["hit3"])
            self.assertLessEqual(r["hit3"], r["hit5"])
            self.assertLessEqual(r["supported_hit5"], r["hit5"])


if __name__ == "__main__":
    unittest.main()
