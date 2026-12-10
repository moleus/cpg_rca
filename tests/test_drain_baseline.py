"""Check frozen training, fallback preservation, and primary score parity."""

import unittest

try:
    import drain3
except ImportError:
    drain3 = None


@unittest.skipIf(drain3 is None, "Optional pinned Drain3 baseline is not installed")
class FrozenDrainTests(unittest.TestCase):
    def test_training_is_frozen_and_new_failure_is_not_learned(self):
        from eval.ranking.run_drain_baseline import frozen_buckets
        before = ["user alice login", "user bob login"]
        after = ["user charlie login", "new failure"]
        counts, info = frozen_buckets(before, after)
        self.assertEqual(len(info["clusters"]), 1)
        self.assertEqual(info["clusters"][0]["training_size"], 2)
        self.assertEqual(info["model_sha256_before_match"], info["model_sha256_after_match"])
        self.assertEqual(info["matched_rows_after"], 1)
        self.assertEqual(counts[1]["text:new failure"], 1)
        self.assertEqual(sum(counts[0].values()), 2)
        self.assertEqual(sum(counts[1].values()), 2)

    def test_empty_training_retains_every_after_row(self):
        from eval.ranking.run_drain_baseline import frozen_buckets
        counts, info = frozen_buckets([], ["new failure"] * 3)
        self.assertEqual(info["clusters"], [])
        self.assertEqual(info["matched_rows_after"], 0)
        self.assertEqual(counts[1], {"text:new failure": 3})

    def test_same_normalization_jsd_and_volume_as_primary(self):
        from eval.ranking.run_drain_baseline import summarize_drain, rank_drain
        from src.online.service_ranking import summarize_logs
        rows = [{"timestamp": -1, "container_name": "svc", "message": "value 12"}] * 30
        rows += [{"timestamp": 1, "container_name": "svc", "message": "value 99"}] * 60
        actual, models = summarize_drain(rows, ["svc", "silent"], 120)
        primary = summarize_logs(rows, candidate_services=["svc", "silent"], window_seconds=120)
        by_name = {s["service"]: s for s in primary["services"]}
        for item in actual["services"]:
            self.assertEqual(item["scores"]["volume_change"], by_name[item["service"]]["scores"]["volume_change"])
            self.assertEqual(item["scores"]["drain_jsd"], 0)
        self.assertEqual(models["svc"]["clusters"][0]["template"], "value <number>")
        ranking = rank_drain(actual, "drain_change")
        self.assertEqual(ranking["method"], "drain_change")
        self.assertEqual(ranking["ranking"][0]["service"], "svc")
        self.assertNotIn("matched_rows_after", ranking["ranking"][0]["why"])


if __name__ == "__main__":
    unittest.main()
