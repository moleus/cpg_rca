import pytest
from eval.ranking.score import evaluate, ranking_metrics


def test_ties_do_not_get_free_credit_from_service_name_order():
    result = ranking_metrics([{"service": "a", "score": 1}, {"service": "b", "score": 1}], "a")
    assert result["ac1"] == 1
    assert result["ac1_ties"] == .5
    assert result["mrr_ties"] == .75


def test_missing_prediction_is_failure_and_controls_are_separate():
    labels = {"one": {"is_fault": True, "root_cause_service": "a", "family": "family"},
              "two": {"is_fault": False, "root_cause_service": None, "family": "family"}}
    report = evaluate({}, labels, ["method"])["aggregate"]["method"]
    assert report["fault_cases"] == report["control_cases"] == 1
    assert report["missing_predictions"] == 2
    assert report["ac1"] == 0
    assert report["alarm_recall"] == 0


def test_duplicates_are_invalid():
    with pytest.raises(ValueError, match="Duplicate"):
        ranking_metrics([{"service": "a", "score": 1}, {"service": "a", "score": 0}], "a")
