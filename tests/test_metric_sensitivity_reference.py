import copy
import json
from pathlib import Path
import tempfile
import unittest

from eval.ranking.metric_sensitivity import run, validate_primary
from eval.ranking.prepare_rcaeval import sha256


class MetricSensitivityReferenceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.payload = {
            "code_commit": "a" * 40, "code_sha256": "b" * 64,
            "source_manifest_sha256": "c" * 64, "candidate_services": ["svc"],
            "predictions": {"evaluation": [{"case_id": "case_1", "max_score": 1,
                                             "ranks": ["svc"]}], "calibration": []},
        }
        self.reference = self.root / "reference.json"
        self.reference.write_text(json.dumps(self.payload))
        self.expected = sha256(self.reference)
        self.primary = self.root / "primary.json"

    def write_primary(self, payload):
        self.primary.write_text(json.dumps(payload))

    def test_metadata_change_needs_a_hash_verified_reference(self):
        self.write_primary(self.payload)
        _, exact = validate_primary(self.primary, self.expected)
        self.assertEqual(exact["mode"], "exact_raw_sha256")
        self.assertEqual(exact["ignored_metadata_fields"], [])
        changed = copy.deepcopy(self.payload)
        changed.update({"code_commit": "d" * 40, "code_sha256": "e" * 64})
        self.write_primary(changed)
        with self.assertRaisesRegex(ValueError, "Primary prediction hash mismatch"):
            validate_primary(self.primary, self.expected)
        actual, record = validate_primary(self.primary, self.expected, self.reference)
        self.assertEqual(actual, changed)
        self.assertEqual(record["mode"], "verified_reference_provenance_only")
        self.assertEqual(record["primary_raw_sha256"], sha256(self.primary))
        self.assertEqual(record["reference_primary_raw_sha256"], self.expected)
        self.assertEqual(record["ignored_metadata_fields"], ["code_commit", "code_sha256"])

    def test_changed_content_cannot_use_provenance_exception(self):
        for mutation in ("score", "boolean_score", "candidate", "source", "unknown_field", "nested_metadata"):
            with self.subTest(mutation=mutation):
                changed = copy.deepcopy(self.payload)
                changed["code_commit"] = "d" * 40
                if mutation == "score":
                    changed["predictions"]["evaluation"][0]["max_score"] = 2
                elif mutation == "boolean_score":
                    changed["predictions"]["evaluation"][0]["max_score"] = True
                elif mutation == "candidate":
                    changed["candidate_services"] = ["different"]
                elif mutation == "source":
                    changed["source_manifest_sha256"] = "f" * 64
                elif mutation == "unknown_field":
                    changed["new_field"] = None
                else:
                    changed["predictions"]["evaluation"][0]["code_commit"] = "not ignored"
                self.write_primary(changed)
                with self.assertRaisesRegex(ValueError, "beyond allowed provenance"):
                    validate_primary(self.primary, self.expected, self.reference)

    def test_reference_hash_must_match_even_if_comparison_would_match(self):
        changed = copy.deepcopy(self.payload)
        changed["code_commit"] = "d" * 40
        self.write_primary(changed)
        self.reference.write_text(json.dumps(changed))
        with self.assertRaisesRegex(ValueError, "Reference primary prediction hash mismatch"):
            validate_primary(self.primary, self.expected, self.reference)

    def test_evidence_hash_is_still_strict_with_valid_reference(self):
        changed = copy.deepcopy(self.payload)
        changed["code_commit"] = "d" * 40
        self.write_primary(changed)
        evidence = self.root / "evidence.gz"
        evidence.write_bytes(b"not the pinned evidence")
        protocol = self.root / "protocol.json"
        protocol.write_text(json.dumps({"primary_predictions_sha256": self.expected,
                                        "source_evidence_sha256": "0" * 64}))
        with self.assertRaisesRegex(ValueError, "Source evidence hash mismatch"):
            run(self.primary, evidence, protocol, self.root / "output.json", self.reference)


if __name__ == "__main__":
    unittest.main()
