import unittest
from collections import defaultdict

from eval.rca_flow_projection import graph_scores, preceding_calls
from eval.rca_rank_benchmark import score


class FlowProjectionTests(unittest.TestCase):
    def test_nearest_preceding_call_carries_guard_and_ignores_distant_rpc(self):
        def node(code, callees=()):
            return {"code": code, "line": "1", "internal_callee_full_names": callees}

        nodes = {"a": node("other()", ("other",)), "b": node("get()", ("get",)),
                 "guard": node("if err != nil"), "log": node("warn()")}
        predecessors = defaultdict(set, {"log": {("guard", "TRUE")},
                                         "guard": {("b", "")}, "b": {("a", "")}})
        routes = preceding_calls("log", nodes, predecessors, {}, {
            "get": [("backend", "BackendServiceClient.Get", "8")],
            "other": [("irrelevant", "OtherServiceClient.List", "9")],
        })
        self.assertEqual(len(routes), 1)
        caller, rpc, hops, distance, _, guards = routes[0]
        self.assertEqual((caller, rpc[0], hops, distance), ("get", "backend", 1, 2))
        self.assertEqual(guards[0]["branch"], "TRUE")

    def test_scope_keeps_other_dependencies_out_and_requires_new_error(self):
        route = {"target": "backend", "method_hops": 1}
        catalog = {"frontend": {"targets": ["backend", "other"],
                                "anchors": [{"prefix": "failed to get item",
                                             "call_id": "4", "routes": [route]}]}}
        baseline = [("frontend", "failed to get item", 2)]
        flat, scoped, reasons = graph_scores(catalog, baseline,
                                             [("frontend", "failed to get item 1", 10)])
        self.assertEqual(flat, {"backend": 4, "other": 4})
        self.assertEqual(scoped, {"backend": 4})
        self.assertEqual(reasons["backend"][0]["call_id"], "4")
        self.assertEqual(graph_scores(catalog, baseline, baseline), ({}, {}, {}))
        self.assertEqual(graph_scores(catalog, [], [("frontend", "request failed", 4)])[1], {})

    def test_candidate_recall_and_assertions_after_ties(self):
        row = {"case": "fixture", "dataset": "RE3-OB", "label": "b",
               "logs": {"stack_change": {"a": 5}, "error_change": {}, "volume_change": {},
                        "error_count": {"a": 5}, "volume_drop": {}, "novel_error": {}},
               "all_rpc": {"b": 10, "c": 10}, "scoped_rpc": {"b": 10}}
        result = score([row], 1)["datasets"]["RE3-OB"]
        self.assertEqual(result["logs_rrf"]["positive_candidate_recall"], 0)
        self.assertEqual(result["logs_scoped_rpc"]["positive_candidate_recall"], 1)
        self.assertEqual(result["logs_scoped_rpc"]["retrieval_at_budget_certain"], 0)
        self.assertEqual(result["logs_scoped_rpc"]["retrieval_at_budget_possible"], 1)
        self.assertEqual(result["logs_scoped_rpc"]["fixed_pool_found"], 0)


if __name__ == "__main__":
    unittest.main()
