import json
import unittest

from cloudops_replay import ppr, rrf
from first_probe import next_open_uses
from prepare_cloudops import get_broad_responses, two_probe_responses
from two_probe import advance, cache_key, pod_signals, policies, resource

HEADER = "NAME READY STATUS RESTARTS AGE\n"


class ReplayTest(unittest.TestCase):
    def test_graph_distributes_only_in_direction(self):
        edges = {"caller": {"callee"}, "callee": set(), "unrelated": set()}
        scores = ppr(edges, {"caller": 1})
        self.assertAlmostEqual(sum(scores.values()), 1)
        self.assertGreater(scores["callee"], 0)
        self.assertNotIn("unrelated", scores)
        self.assertEqual(rrf({"caller": 2, "callee": 2})["caller"],
                         rrf({"caller": 2, "callee": 2})["callee"])

    def test_pod_candidate_requires_a_unique_row(self):
        row = "app-7c8866657f-db778 1/2 CrashLoopBackOff 4 (61s ago) 2m31s"
        other = "other-7c8866657f-db778 1/2 CrashLoopBackOff 4 (61s ago) 2m31s"
        self.assertEqual(pod_signals(HEADER + row)[1], "app")
        self.assertIsNone(pod_signals(HEADER + row + "\n" + other)[1])
        self.assertTrue(pod_signals(None)[0]["table_missing"])

    def test_precedence_and_observation_are_both_required(self):
        alert = {"tool_name": "GetAlerts", "arguments": {}, "evidence_patterns": []}
        pod = {"tool_name": "GetResources", "arguments": {"resource_type": ["pods", "po"]},
               "evidence_patterns": [{"kind": "literal", "value": "CrashLoopBackOff"}]}
        rubric = {
            "milestones": [
                {"id": "M0", "admissible_tool_uses": [alert]},
                {"id": "M1", "admissible_tool_uses": [pod]},
            ],
            "dependency_edges": [{"from": "M0", "to": "M1", "relation": "precedes"}],
        }
        self.assertEqual(next_open_uses(rubric), [pod])
        call = resource("pods", "ns")
        self.assertEqual(advance(rubric, set(), call, "CrashLoopBackOff"), (set(), False))
        self.assertEqual(advance(rubric, {"M0"}, call, "healthy"), (set(), False))
        self.assertEqual(advance(rubric, {"M0"}, call, "CrashLoopBackOff"), ({"M1"}, False))

    def test_masked_observation_costs_a_call_and_changes_selection(self):
        case = {
            "namespace": "ns", "rubric": {"milestones": [], "dependency_edges": []},
            "cache": {
                cache_key(resource("pods", "ns")): HEADER + "app-7c8866657f-db778 1/2 Error 2 3m",
                cache_key(resource("endpoints", "ns")): "NAME ENDPOINTS AGE",
            },
        }
        outcomes = policies(case)
        self.assertTrue(outcomes["adaptive_pods"]["second"].startswith("GetErrorLogs:"))
        masked = outcomes["adaptive_pods_hidden_first"]
        self.assertEqual(2, masked["calls"])
        self.assertIn('"resource_type":"endpoints"', masked["second"])
        self.assertEqual(1, masked["first_unavailable"])

    def test_source_projection_retains_only_evaluated_responses(self):
        def key(resource_type, **kwargs):
            return "GetResources:" + json.dumps(
                {"resource_type": resource_type, "name": "", "namespace": "train-ticket", **kwargs}
            )

        responses = {
            key("pods"): "pods",
            key("endpoints"): "endpoints",
            key("deployments"): "deployments",
            key("pods", output_wide=True): "more fields",
            "GetAppYAML:{}": "unused configuration",
            "GetErrorLogs:{}": {},
            "GetAlerts:{}": {"alerts": []},
        }
        self.assertEqual(get_broad_responses(responses), {
            key("pods"): "pods", key("endpoints"): "endpoints",
        })
        self.assertEqual(two_probe_responses(responses, "train-ticket"), {
            key("pods"): "pods", key("endpoints"): "endpoints", key("deployments"): "deployments",
            "GetErrorLogs:{}": {}, "GetAlerts:{}": {"alerts": []},
        })


if __name__ == "__main__":
    unittest.main()
