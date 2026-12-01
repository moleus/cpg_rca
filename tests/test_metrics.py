import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from eval import metrics


def write_ranking(directory, incident, field, values):
    (directory / f"{incident}.json").write_text(json.dumps({"return": {field: values}}))


class DirectoryMetricsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.predictions = self.root / "predictions"
        self.truth = self.root / "truth"
        self.predictions.mkdir()
        self.truth.mkdir()
        write_ranking(self.truth, "one", "real_root_cause", ["payment"])
        write_ranking(self.truth, "two", "real_root_cause", ["shipping"])

    def evaluate_dirs(self):
        output = self.root / "report.json"
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            status = metrics.main([
                "--predictions-dir", str(self.predictions), "--ground-truth-dir", str(self.truth),
                "--ks", "1", "--output", str(output),
            ])
        self.assertEqual(status, 0)
        return json.loads(output.read_text()), stdout.getvalue()

    def test_missing_prediction_scores_zero_and_orphan_is_diagnostic(self):
        write_ranking(self.predictions, "one", "potential_root_cause", ["payment"])
        (self.predictions / "orphan.json").write_text("not scoring input")

        report, stdout = self.evaluate_dirs()

        aggregate = report["aggregate"]
        self.assertEqual(aggregate["bug_count"], 2)
        self.assertEqual(aggregate["missing_prediction_count"], 1)
        for key in ("mrr", "ac@1", "recall@1"):
            self.assertEqual(aggregate[key], 0.5)
        self.assertEqual(report["per_bug"]["two"], metrics.evaluate_bug([], ["shipping"], [1]))
        self.assertEqual(report["diagnostics"], {
            "missing_prediction_ids": ["two"],
            "orphan_prediction_ids": ["orphan"],
            "orphan_prediction_count": 1,
        })
        self.assertIn("Evaluated 2 bugs", stdout)
        self.assertIn("Missing predictions: 1", stdout)
        self.assertIn("Orphan IDs         : orphan", stdout)

    def test_complete_pairs_keep_scores_and_count_empty_prediction_as_present(self):
        write_ranking(self.predictions, "one", "potential_root_cause", ["cache", "payment"])
        write_ranking(self.predictions, "two", "potential_root_cause", [])
        report, _ = self.evaluate_dirs()

        self.assertEqual(report["aggregate"]["mrr"], 0.25)
        self.assertEqual(report["aggregate"]["ac@1"], 0)
        self.assertEqual(report["aggregate"]["missing_prediction_count"], 0)
        self.assertEqual(report["diagnostics"]["orphan_prediction_count"], 0)

    def test_all_missing_is_a_valid_zero_report(self):
        report, _ = self.evaluate_dirs()

        aggregate = report["aggregate"]
        self.assertEqual(aggregate["bug_count"], 2)
        self.assertEqual(aggregate["missing_prediction_count"], 2)
        self.assertEqual(aggregate["mrr"], 0)
        self.assertEqual(aggregate["ac@1"], 0)

    def test_single_json_keeps_report_shape_and_scores(self):
        source = self.root / "source.json"
        output = self.root / "report.json"
        cases = {"one": {"prediction": ["cache", "Payment"], "ground_truth": ["payment"]}}
        source.write_text(json.dumps(cases))

        with contextlib.redirect_stdout(io.StringIO()):
            status = metrics.main(["--input", str(source), "--ks", "1", "--output", str(output)])
        self.assertEqual(status, 0)
        report = json.loads(output.read_text())
        self.assertEqual(report, metrics.run(cases, [1]))
        self.assertEqual(report["aggregate"]["mrr"], 0.5)
