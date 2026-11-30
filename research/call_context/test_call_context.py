import unittest

from call_context import explore


def execute_control():
    events = []
    def child():
        events.append("X")
    events.append("A")
    child()
    events.append("B")
    child()
    events.append("D")
    return "".join(events)


def straight_method(method, events):
    nodes = []
    ids = ["start@" + method]
    for i, (marker, target) in enumerate(events):
        key = f"{method}@{i}"
        ids.append(key)
        nodes.append({
            "node_id": key, "kind": "call", "code": target or marker,
            "call_node_ids": [marker or key], "callee_full_names": [target or "log"],
            "internal_callee_full_names": [target] if target else [],
        })
    ids.append("return@" + method)
    nodes.append({"node_id": ids[-1], "kind": "return", "code": "return",
                  "call_node_ids": [], "callee_full_names": [], "internal_callee_full_names": []})
    return {"start_node_id": ids[0], "return_node_ids": [ids[-1]], "nodes": nodes,
            "method_node_id": method, "edges": [
                {"source_id": l, "target_id": r, "condition": ""} for l, r in zip(ids, ids[1:])]}


def fixture():
    return {"entrypoint_node_id": "root", "entrypoint_name": "root", "entrypoint_full_name": "root",
            "methods": {"root": straight_method("root", [
                ("A", ""), ("", "child"), ("B", ""), ("", "child"), ("D", "")]),
                        "child": straight_method("child", [("X", "")])}}


class TestCallSites(unittest.TestCase):
    def test_return_to_site(self):
        flow = fixture()
        self.assertEqual(execute_control(), "AXBXD")
        self.assertEqual(explore(flow, "ABDX", execute_control())[0], "possible")
        self.assertEqual(explore(flow, "ABDX", "AXD")[0], "impossible")
        self.assertEqual(explore(flow, "ABDX", "")[0], "impossible")

    def test_limits_are_unknown(self):
        flow = fixture()
        for limit in [dict(max_states=2), dict(max_depth=0)]:
            self.assertEqual(explore(flow, "ABDX", "AXBXD", **limit)[0], "unknown")
        flow["methods"]["child"] = straight_method("child", [("", "child")])
        self.assertIn("recursive_call", explore(flow, "ABDX", "AXD")[2])
        self.assertEqual(explore(flow, "ABDX", "AXD")[0], "unknown")

    def test_mixed_call_and_log_stops(self):
        flow = fixture()
        flow["methods"]["root"]["nodes"][1]["call_node_ids"] = ["X"]
        self.assertEqual(explore(flow, "ABDX", "AXBXD")[0], "unknown")


class TestOnlineBoutique(unittest.TestCase):
    def test_child_logs_return_to_main(self):
        import json
        from pathlib import Path

        case = json.loads(Path(__file__).with_name("adservice.json").read_text())
        sequence = ["30064771280", "30064771291", "30064771333"]
        verdict, observed, issues, _ = explore(case["flow"], case["catalog"], sequence)
        self.assertEqual(verdict, "possible")
        self.assertFalse(issues)
        self.assertEqual([next(method.split("(")[0] for method, site in observed if site == key)
                          for key in sequence],
                         ["hipstershop.AdServiceClient.getAds:void"] * 2 +
                         ["hipstershop.AdServiceClient.main:void"])
