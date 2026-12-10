import math
import unittest

import numpy as np
import pandas as pd

from eval.ranking.metric_baseline import rank_metrics


class MetricBaselineTests(unittest.TestCase):
    def test_signed_change_and_sample_standard_deviation(self):
        frame = pd.DataFrame({"time": [-3, -2, -1, 0, 1, 2],
                              "a_cpu": [1, 2, 3, 5, 6, 7], "b_cpu": [5, 6, 7, 1, 2, 3]})
        result, evidence = rank_metrics(frame, ["a", "b"])
        self.assertEqual(result["ranks"], ["a", "b"])
        self.assertEqual(evidence[0]["score"], 4.0)
        self.assertEqual(evidence[0]["std_before_ddof1"], 1.0)
        self.assertEqual(evidence[1]["signed_change"], -4.0)
        self.assertEqual(evidence[1]["signed_normalized_change"], -4.0)

    def test_epsilon_floor_is_explicit(self):
        frame = pd.DataFrame({"time": [-2, -1, 0, 1], "a_cpu": [0, 0, 1, 1]})
        result, evidence = rank_metrics(frame, ["a"])
        self.assertEqual(result["max_score"], 1_000_000.0)
        self.assertTrue(evidence[0]["epsilon_denominator"])
        self.assertEqual(evidence[0]["denominator"], 1e-6)

    def test_missing_values_are_not_filled_and_external_service_is_excluded(self):
        frame = pd.DataFrame({"time": [-2, -1, 0, 1], "a_cpu": [np.nan, 1, 2, 3],
                              "a-external_error": [0, 0, 10, 10]})
        result, evidence = rank_metrics(frame, ["a"])
        self.assertEqual(result["ranks"], [])
        reasons = {e["metric"]: e["excluded"] for e in evidence}
        self.assertEqual(reasons["a_cpu"], "fewer_than_two_finite_samples_in_a_half")
        self.assertEqual(reasons["a-external_error"], "outside_candidate_service_universe")

    def test_window_end_is_excluded(self):
        frame = pd.DataFrame({"time": [-121, -120, -1, 0, 119, 120], "a_cpu": [999, 1, 1, 2, 2, 999]})
        result, evidence = rank_metrics(frame, ["a"])
        self.assertEqual(result["rows"], {"before": 2, "after": 2})
        self.assertEqual(evidence[0]["median_before"], 1)
        self.assertEqual(evidence[0]["median_after"], 2)


if __name__ == "__main__":
    unittest.main()
