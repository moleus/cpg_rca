"""Check measurement boundaries and the paired overhead calculation."""

import importlib.util
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

EXPERIMENT = Path(__file__).resolve().parents[1] / "experiments" / "aggregation-coverage"
sys.path.insert(0, str(EXPERIMENT))
spec = importlib.util.spec_from_file_location("call_site_overhead", EXPERIMENT / "call_site_overhead.py")
overhead = importlib.util.module_from_spec(spec)
spec.loader.exec_module(overhead)


class OverheadTests(unittest.TestCase):
    def test_java_pid_excludes_the_performance_analyzer_jvm(self):
        rows = ("PID COMMAND\n10 /jdk/bin/java -Xmx768m org.opensearch.bootstrap.OpenSearch\n"
                "22 /jdk/bin/java org.opensearch.performanceanalyzer.PerformanceAnalyzerApp\n")
        with patch.object(overhead, "command", return_value=rows):
            self.assertEqual(overhead.java_pid(), 10)

    def test_java_process_sample_uses_cpu_ticks_and_memory_bytes(self):
        sample = overhead.process_sample(os.getpid())
        self.assertGreaterEqual(sample["cpu_seconds"], 0)
        self.assertGreater(sample["rss_bytes"], 0)
        self.assertGreaterEqual(sample["peak_rss_bytes"], sample["rss_bytes"])

    def test_mode_orders_balance_every_position(self):
        self.assertEqual(len(overhead.MODE_ORDERS), 3)
        for column in zip(*overhead.MODE_ORDERS):
            self.assertEqual(set(column), set(overhead.MODES))

    def test_compare_matches_the_same_round_before_taking_median(self):
        results = []
        for round_id, base in enumerate((10, 100, 1000), 1):
            for mode, multiplier in (("none", 1), ("method-entry", 1.1), ("call-sites", 1.5)):
                results.append({"round": round_id, "mode": mode, "memory_after": {"rss_bytes": base * multiplier},
                                **{key: base * multiplier for key in ("client_p50_ms", "client_p95_ms",
                                    "server_cpu_us_per_request", "wall_seconds")}})
        report = overhead.summarize(results)
        self.assertAlmostEqual(report["method-entry"]["client_p50_ms"]["median_percent"], 10)
        self.assertEqual(report["call-sites"]["client_p50_ms"]["paired_percent"], [50, 50, 50])
        for result in results:
            if result["mode"] == "none":
                result["server_cpu_us_per_request"] = 0
        report = overhead.summarize(results)
        self.assertIsNone(report["call-sites"]["server_cpu_us_per_request"]["median_percent"])
        self.assertEqual(report["call-sites"]["server_cpu_us_per_request"]["valid_pairs"], 0)

    def test_snapshot_rejects_transform_errors_and_partial_output(self):
        for text in ("callsites\t123\nerror\tbroken class\nend\n", "callsites\t123\n"):
            with self.subTest(text=text), patch.object(overhead, "command", return_value=text):
                with self.assertRaises(ValueError):
                    overhead.snapshot("call-sites")

    def test_query_validates_correctness_after_timing(self):
        class FakeClient:
            def request(self, *args):
                return {"timed_out": False, "_shards": {"failed": 0}, "aggregations": {
                    "verbs": {"buckets": [{"key": "get", "doc_count": 86, "all": {
                        "buckets": [{"doc_count": 172}]}}]}}}
        self.assertGreaterEqual(overhead.query(FakeClient(), "{}", {"get": [86, 172]}), 0)
        with self.assertRaises(ValueError):
            overhead.query(FakeClient(), "{}", {"get": [86, 86]})


if __name__ == "__main__":
    unittest.main()
