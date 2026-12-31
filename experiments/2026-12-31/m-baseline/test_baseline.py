import json
import math
import unittest

import rank
import replay
import unread


def flow(names, links=None):
    methods = {}
    for i, name in enumerate(names):
        calls = (links or {}).get(name, [])
        methods[name] = {"method_node_id": str(i),
                         "nodes": [{"code": "", "internal_callee_full_names": calls}]}
    return {"methods": methods}


class RetrievalTests(unittest.TestCase):
    def test_tokens_and_dedup(self):
        self.assertEqual(rank.tokens("TLSRetry_count fetchID2 128"), ["tls", "retry", "count", "fetch", "id2"])
        query, frames = rank.evidence(replay.observation("retry", ["retry"] * 3, ["A.f"] * 2))
        self.assertEqual(query, {"retry": 2, "a": 1, "f": 1})
        self.assertEqual(frames, ["A.f"])

    def test_bm25_math(self):
        docs = rank.documents([flow(["red", "blue"])])
        self.assertAlmostEqual(rank.bm25(docs, {"red": 2}, False)["red"], math.log(2))
        self.assertAlmostEqual(rank.bm25(docs, {"red": 2}, True)["red"],
                               2 * math.log(2) * 2 * 2.2 / 3.2)

    def test_reject_label_fields_and_lookahead(self):
        r = replay.observation("retry", ["failed"], [])
        for bad in [{**r, "ground_truth": "leak"}, {**r, "snapshot_at": 2},
                    {**r, "cutoff": 1}, {**r, "events": r["events"][::-1]},
                    {**r, "events": [dict(kind="fix", text="patched", at=1)]}]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                rank.evidence(bad)

    def test_exact_is_case_sensitive_qualified_and_ordered(self):
        f = flow(["P.get", "Q.get", "R.make", "P.getAll"])
        for short in ("get", "q.get", "P.get:other"):
            out = rank.predict([f], replay.observation("make", [], [short]))
            self.assertEqual(out["field"], out["exact"])
        out = rank.predict([f], replay.observation("make", [], ["Q.get", "P.get", "Q.get"]))
        self.assertEqual(out["exact"]["top"][:2], ["Q.get", "P.get"])

    def test_graph_uses_internal_calls_only(self):
        f = flow(["P.a", "P.b", "P.c", "P.d", "P.e"],
                 {"P.a": ["P.e", "outside", "P.e", "P.a"]})
        out = rank.predict([f], replay.observation("b c", [], ["P.a"]), controls=True)
        self.assertEqual(out["calls"]["top"][:2], ["P.a", "P.e"])
        self.assertEqual(len(out), 8)
        for arm in out.values():
            self.assertEqual(len(set(arm["top"])), 3)
            self.assertTrue(set(arm["top"]) <= f["methods"].keys())

    def test_abstain_and_break_ties_independent_of_order(self):
        f = flow(["P.a", "P.b", "P.c", "P.d"])
        empty = rank.predict([f], replay.observation("nothing", [], []))
        self.assertTrue(all(not r["top"] for r in empty.values()))
        r = replay.observation("P", [], [])
        tied = rank.predict([f], r)
        self.assertTrue(all(x["tie_at_k"] for x in tied.values()))
        self.assertEqual(tied, rank.predict([flow(list(reversed(f["methods"])))], r))

    def test_identical_and_conflicting_duplicates(self):
        f = flow(["P.a", "P.b"])
        self.assertEqual(rank.documents([f]), rank.documents([f, f]))
        with self.assertRaises(ValueError):
            rank.documents([f, flow(["P.b"])])
        with self.assertRaises(ValueError):
            rank.documents([])

    def test_unread_control(self):
        rows = unread.run()
        self.assertEqual(rows, json.loads((replay.HERE / "unread.json").read_text()))
        self.assertTrue(all(r["equal_promotions"] and r["equal_lists"] for r in rows))
        self.assertEqual(sum(r["unread_target"] for r in rows), 8)
        changed = [r for r in rows if bool(r["ranks"]["field"]) != bool(r["ranks"]["calls"])]
        self.assertEqual(len(changed), 2)
        self.assertTrue(all(r["tie_sensitive"] == ["field"] for r in changed))

    def test_all_cases_and_bounded_predictions(self):
        cases, oracle = replay.prepare()
        self.assertEqual(len(cases), 12)
        outputs = [replay.predict_both(*c) for c in cases]
        for pair in outputs:
            self.assertEqual(pair["no_stack"]["exact"], pair["no_stack"]["field"])
            for view in pair.values():
                self.assertEqual(len(view), 4 + 19)
                for pred in view.values():
                    self.assertEqual(len(pred["top"]), rank.K)
        actual = replay.score(cases, outputs, oracle)
        self.assertEqual(actual, json.loads((replay.HERE / "results.json").read_text()))


if __name__ == "__main__":
    unittest.main()
