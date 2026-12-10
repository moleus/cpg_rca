import json
from pathlib import Path
import tempfile
import unittest

from eval.ranking.metric_baseline import evaluate


class MetricEvaluationCompletenessTests(unittest.TestCase):
    def fixture(self):
        answers, predictions = [], []
        for is_fault, prefix, score in ((True, "fault", 2.0), (False, "control", 0.0)):
            for i in range(90):
                case_id = f"{prefix}_{i:03d}"
                answers.append({"case_id": case_id, "is_fault": is_fault,
                                "root_cause_service": "svc" if is_fault else None,
                                "group": "svc:cpu", "repetition": 1})
                predictions.append({"case_id": case_id, "ranks": ["svc"], "max_score": score})
        calibration = [{"case_id": f"calibration_{i:03d}", "ranks": ["svc"], "max_score": 1.0} for i in range(90)]
        return {"method": "test", "predictions": {"evaluation": predictions, "calibration": calibration}}, {"answers": answers}

    def score(self, prediction, answers):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "predictions.json").write_text(json.dumps(prediction))
            (root / "answers.json").write_text(json.dumps(answers))
            evaluate(root / "predictions.json", root / "answers.json", root / "report.json")
            return json.loads((root / "report.json").read_text())

    def test_missing_control_is_unknown_with_full_denominator(self):
        prediction, answers = self.fixture()
        prediction["predictions"]["evaluation"] = [p for p in prediction["predictions"]["evaluation"] if p["case_id"] != "control_000"]
        report = self.score(prediction, answers)
        self.assertEqual(report["missing_predictions"], 1)
        self.assertEqual(report["alarm"]["control_total"], 90)
        self.assertEqual(report["alarm"]["control_completed_cases"], 89)
        self.assertIsNone(report["alarm"]["control_false_alarm_rate"])
        self.assertEqual(report["alarm"]["control_false_alarm_rate_bounds"], {"low": 0, "high": 1 / 90})
        case = next(p for p in report["cases"] if p["case_id"] == "control_000")
        self.assertIsNone(case["alert"])

    def test_missing_fault_stays_in_ranking_and_alarm_denominators(self):
        prediction, answers = self.fixture()
        prediction["predictions"]["evaluation"] = [p for p in prediction["predictions"]["evaluation"] if p["case_id"] != "fault_000"]
        report = self.score(prediction, answers)
        self.assertEqual(report["fault_windows"]["n"], 90)
        self.assertEqual(report["fault_windows"]["top1_count"], 89)
        self.assertEqual(report["alarm"]["fault_total"], 90)
        self.assertEqual(report["alarm"]["fault_unknown_cases"], 1)
        self.assertIsNone(report["alarm"]["alarm_recall"])
        self.assertEqual(report["alarm"]["alarm_recall_bounds"], {"low": 89 / 90, "high": 1})

    def test_failed_nonfinite_and_incomplete_calibration_never_mean_healthy(self):
        for kind in ("failed", "nonfinite", "calibration"):
            with self.subTest(kind=kind):
                prediction, answers = self.fixture()
                if kind == "failed":
                    prediction["predictions"]["evaluation"][90]["status"] = "failed"
                elif kind == "nonfinite":
                    prediction["predictions"]["evaluation"][90]["max_score"] = float("nan")
                else:
                    prediction["predictions"]["calibration"].pop()
                report = self.score(prediction, answers)
                self.assertIsNone(report["alarm"]["control_false_alarm_rate"])
                if kind == "calibration":
                    self.assertIsNone(report["alarm"]["threshold"])
                    self.assertEqual(report["unknown_alarm_predictions"], 180)
                    self.assertEqual(report["alarm"]["calibration_missing_predictions"], 1)
                    self.assertEqual(report["alarm"]["control_false_alarm_rate_bounds"], {"low": 0, "high": 1})
                else:
                    self.assertEqual(report["failed_predictions"], 1)
                    self.assertEqual(report["alarm"]["control_unknown_cases"], 1)
                    self.assertEqual(report["nonfinite_predictions"], int(kind == "nonfinite"))


if __name__ == "__main__":
    unittest.main()
