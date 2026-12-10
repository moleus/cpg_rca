import unittest

from eval.ranking.metric_sensitivity import filter_floor, tie_metrics


class MetricSensitivityTests(unittest.TestCase):
    def test_floor_equality_is_removed_and_absence_is_explicit(self):
        data = [
            {"metric": "a_x", "service": "a", "score": 100, "std_before_ddof1": 1e-6, "epsilon": 1e-6},
            {"metric": "b_x", "service": "b", "score": 3, "std_before_ddof1": 1, "epsilon": 1e-6},
        ]
        result, removed = filter_floor(data, ["a", "b"])
        self.assertEqual(removed, 1)
        self.assertEqual(result["ranks"], ["b", "a"])
        first = result["services"][0]
        self.assertTrue(first["no_evidence"])
        self.assertEqual(first["score"], 0)

    def test_tied_positions_receive_expected_credit(self):
        prediction = {"services": [{"service": "a", "score": 1}, {"service": "b", "score": 1},
                                   {"service": "c", "score": 0}]}
        result = tie_metrics(prediction, "b")
        self.assertEqual(result["ac1_ties"], 0.5)
        self.assertEqual(result["ac3_ties"], 1)
        self.assertEqual(result["mrr_ties"], 0.75)

    def test_anchored_close_score_groups_have_unit_top1_credit(self):
        prediction = {"services": [{"service": "a", "score": 1 + 1.5e-12},
                                   {"service": "b", "score": 1 + 0.75e-12},
                                   {"service": "c", "score": 1}]}
        scores = [tie_metrics(prediction, service) for service in ("a", "b", "c")]
        self.assertEqual(sum(x["ac1_ties"] for x in scores), 1.0)
        self.assertEqual([x["tie_size"] for x in scores], [2, 2, 1])


if __name__ == "__main__":
    unittest.main()
