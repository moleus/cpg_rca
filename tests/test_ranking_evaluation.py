import json

import pytest
from eval.ranking.score import evaluate, main, ranking_metrics
from src.online.service_ranking import METHODS


def test_ties_do_not_get_free_credit_from_service_name_order():
    result = ranking_metrics([{"service": "a", "score": 1}, {"service": "b", "score": 1}], "a")
    assert result["ac1"] == 1
    assert result["ac1_ties"] == .5
    assert result["mrr_ties"] == .75


def test_near_equal_ties_assign_one_total_top_rank_across_all_possible_truths():
    ranking = [{"service": name, "score": score}
               for name, score in zip("abc", [1.5e-12, .75e-12, 0], strict=True)]
    metrics = [ranking_metrics(ranking, name) for name in "abc"]
    assert [row["ac1_ties"] for row in metrics] == [.5, .5, 0]
    assert sum(row["ac1_ties"] for row in metrics) == 1


def test_missing_prediction_is_failure_and_controls_are_separate():
    labels = {"one": {"is_fault": True, "root_cause_service": "a", "family": "family"},
              "two": {"is_fault": False, "root_cause_service": None, "family": "family"}}
    report = evaluate({}, labels, ["method"])["aggregate"]["method"]
    assert report["fault_cases"] == report["control_cases"] == 1
    assert report["missing_predictions"] == 2
    assert report["ac1"] == 0
    assert report["alarm_recall"] == 0
    assert report["fault_no_signal"] == 0
    assert report["fault_unknown_cases"] == report["control_unknown_cases"] == 1
    assert report["fault_completion_rate"] == report["control_completion_rate"] == 0
    assert report["control_false_alarm_rate"] is None
    assert report["control_false_alarm_rate_completed"] is None
    assert report["control_false_alarm_rate_bounds"] == {"low": 0, "high": 1}


def test_duplicates_are_invalid():
    with pytest.raises(ValueError, match="Duplicate"):
        ranking_metrics([{"service": "a", "score": 1}, {"service": "a", "score": 0}], "a")


def prediction(*, alarm):
    return {"methods": {"method": {
        "calibration": {"alarm": alarm}, "status": "ranked_change",
        "ranking": [{"service": "a", "score": 1}],
    }}}


def test_missing_control_is_unknown_and_full_denominators_are_visible():
    labels = {
        "fault_complete": {"is_fault": True, "root_cause_service": "a", "family": "synthetic"},
        "fault_missing": {"is_fault": True, "root_cause_service": "a", "family": "synthetic"},
        **{name: {"is_fault": False, "root_cause_service": None, "family": "synthetic"}
           for name in ("control_alarm", "control_quiet", "control_missing")},
    }
    predictions = {
        "fault_complete": prediction(alarm=True),
        "control_alarm": prediction(alarm=True),
        "control_quiet": prediction(alarm=False),
    }
    report = evaluate(predictions, labels, ["method"])
    aggregate = report["aggregate"]["method"]
    assert aggregate["fault_cases"] == 2
    assert aggregate["control_cases"] == 3
    assert aggregate["alarm_recall"] == aggregate["ac1_ties"] == .5
    assert aggregate["fault_completion_rate"] == .5
    assert aggregate["control_completed_cases"] == 2
    assert aggregate["control_completion_rate"] == pytest.approx(2 / 3)
    assert aggregate["control_unknown_cases"] == 1
    assert aggregate["control_false_alarm_rate"] is None
    assert aggregate["control_false_alarm_rate_completed"] == .5
    assert aggregate["control_false_alarm_rate_bounds"] == {"low": 1 / 3, "high": 2 / 3}
    assert report["per_case"]["control_missing"]["method"] == {
        "available": False, "alarm": None, "no_signal": None,
    }


def test_complete_controls_keep_the_full_control_false_alarm_rate():
    labels = {name: {"is_fault": False, "root_cause_service": None, "family": "synthetic"}
              for name in ("alarm", "quiet")}
    report = evaluate({"alarm": prediction(alarm=True), "quiet": prediction(alarm=False)},
                      labels, ["method"])["aggregate"]["method"]
    assert report["control_false_alarm_rate"] == .5
    assert report["control_false_alarm_rate_completed"] == .5
    assert report["control_false_alarm_rate_bounds"] == {"low": .5, "high": .5}
    assert report["control_unknown_cases"] == 0


def test_cli_keeps_all_frozen_methods_when_every_prediction_is_missing(tmp_path):
    predictions = tmp_path / "synthetic_predictions.json"
    predictions.write_text(json.dumps({"predictions": {}}))
    labels = tmp_path / "synthetic_labels.json"
    labels.write_text(json.dumps({"answers": [
        {"case_id": "fault", "is_fault": True, "root_cause_service": "a", "group": "synthetic"},
        {"case_id": "control", "is_fault": False, "root_cause_service": None, "group": "synthetic"},
    ]}))
    output = tmp_path / "synthetic_report.json"
    main(["--predictions", str(predictions), "--answers", str(labels), "--output", str(output)])
    report = json.loads(output.read_text())
    assert report["expected_methods"] == list(METHODS)
    assert set(report["aggregate"]) == set(METHODS)
    for method in METHODS:
        assert report["aggregate"][method]["missing_predictions"] == 2
        assert report["aggregate"][method]["ac1_ties"] == 0
        assert report["aggregate"][method]["control_false_alarm_rate"] is None


def test_default_methods_keep_a_method_that_is_missing_from_every_case():
    labels = {"fault": {"is_fault": True, "root_cause_service": "a", "family": "synthetic"}}
    completed = prediction(alarm=True)["methods"]["method"]
    report = evaluate({"fault": {"methods": {"text_change": completed}}}, labels)
    assert report["aggregate"]["text_change"]["ac1_ties"] == 1
    assert report["aggregate"]["code_change"]["missing_predictions"] == 1
    assert report["aggregate"]["code_change"]["ac1_ties"] == 0
    assert report["paired_primary_contrast"]["ac1_ties_difference"] == -1


def test_controls_only_do_not_fail_the_paired_contrast():
    labels = {"control": {"is_fault": False, "root_cause_service": None, "family": "synthetic"}}
    report = evaluate({}, labels)
    assert report["paired_primary_contrast"]["ac1_ties_difference"] is None
    assert report["paired_primary_contrast"]["interval"] is None


def test_incomplete_calibration_preserves_ranking_but_has_no_negative_alarm_credit():
    labels = {
        "fault": {"is_fault": True, "root_cause_service": "a", "family": "synthetic"},
        "control": {"is_fault": False, "root_cause_service": None, "family": "synthetic"},
    }
    predictions = {name: prediction(alarm=None) for name in labels}
    report = evaluate(predictions, labels, ["method"])["aggregate"]["method"]
    assert report["missing_predictions"] == 0
    assert report["fault_ranked_cases"] == report["control_ranked_cases"] == 1
    assert report["unknown_alarm_predictions"] == 2
    assert report["ac1_ties"] == 1
    assert report["alarm_recall"] == 0
    assert report["control_unknown_cases"] == 1
    assert report["control_false_alarm_rate"] is None
    assert report["control_false_alarm_rate_bounds"] == {"low": 0, "high": 1}
