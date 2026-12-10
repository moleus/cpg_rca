"""Data boundaries that keep the ranking experiment valid."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import pandas as pd

from eval.ranking.download_rcaeval import destination, download
from eval.ranking.prepare_rcaeval import make_task_ids, prepare, validate_blind, window


class RankingDataTests(unittest.TestCase):
    def test_equal_windows_exclude_right_boundary(self):
        source = pd.DataFrame({"timestamp": [879, 880, 999, 1000, 1119, 1120],
                               "container_name": ["svc"] * 6, "message": ["event"] * 6})
        result = window(source, 1000, 120)
        self.assertEqual(list(result.timestamp), [-120, -1, 0, 119])
        self.assertEqual(sum(result.timestamp < 0), 2)
        self.assertEqual(sum(result.timestamp >= 0), 2)

    def test_task_order_does_not_depend_on_source_list_order(self):
        first = make_task_ids(["re3ob_a_f1_1", "re3ob_b_f2_1"], "test")
        second = make_task_ids(["re3ob_b_f2_1", "re3ob_a_f1_1"], "test")
        self.assertEqual(first, second)
        self.assertEqual(len(set(first.values())), 4)
        self.assertTrue(all(name.startswith("case_") for name in first.values()))

    def test_blind_audit_rejects_answer_keys_and_case_names(self):
        for value in ({"data": {"root_cause_service": "svc"}},
                      {"filename": "re3ob_emailservice_f3_1/logs.csv"},
                      ["trace from re2ob_cartservice_cpu_3"]):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_blind(value)
        validate_blind({"message": "emailservice failed to send a message", "candidate_services": ["emailservice"]})

    def test_answers_cannot_be_written_under_blind_tree(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            with self.assertRaisesRegex(ValueError, "outside the blind tree"):
                prepare(root / "unused.json", root / "source", root / "blind",
                        root / "blind/answers.json", root / "validation.json")

    def test_overlapping_controls_fail_before_loading_data(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            with self.assertRaisesRegex(ValueError, "disjoint"):
                prepare(root / "unused.json", root / "source", root / "blind",
                        root / "answers.json", root / "validation.json", 120, -100)

    def test_download_rejects_escaping_path(self):
        with tempfile.TemporaryDirectory() as raw:
            with self.assertRaises(ValueError):
                destination(Path(raw), "../outside")

    def test_cached_corruption_fails_without_network(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "payload").write_bytes(b"corrupt")
            revision = "a" * 40
            manifest = {"dataset": "phamquiluan/RCAEval", "revision": revision, "files": [{
                "path": "payload", "bytes": 4, "sha256": hashlib.sha256(b"good").hexdigest(),
                "url": f"https://huggingface.co/datasets/phamquiluan/RCAEval/resolve/{revision}/payload",
            }]}
            path = root / "manifest.json"
            path.write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                download(path, root, offline=True)


if __name__ == "__main__":
    unittest.main()
