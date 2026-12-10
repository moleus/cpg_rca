import json
import math

import pytest

from src.online.service_ranking import (
    StaticCatalog, apply_calibration, js_divergence, normalize_message,
    rank_services, summarize_logs,
)


def row(t, service="a", message="request complete"):
    return {"timestamp": t, "container_name": service, "message": message}


def test_equal_windows_exclude_right_boundary_and_keep_zero_in_after():
    summary = summarize_logs([row(-121), row(-120), row(-1), row(0), row(119), row(120)])
    assert summary["used_rows"] == 4
    assert summary["excluded_rows"] == 2
    item = summary["services"][0]
    assert (item["rows_before"], item["rows_after"]) == (2, 2)
    assert item["scores"]["text_change"] == 0


def test_rank_depends_on_observations_not_input_order_or_service_labels():
    rows = [row(-1), row(1), row(-1, "b"), row(1, "b", "failed to send request")]
    a = summarize_logs(rows)
    b = summarize_logs(reversed(rows))
    assert a == b
    assert rank_services(a)["ranking"][0]["service"] == "b"


def test_no_logs_remains_candidate_and_is_not_reported_healthy():
    summary = summarize_logs([], candidate_services=["no_logs"])
    result = rank_services(summary)
    assert result["status"] == "no_signal"
    assert result["ranking"][0]["service"] == "no_logs"
    assert "no logs" in " ".join(result["ranking"][0]["limits"])


def test_silence_is_volume_change_not_invented_distribution():
    item = summarize_logs([row(-1)] * 100)["services"][0]
    assert item["scores"]["text_jsd"] == 0
    assert item["scores"]["volume_change"] == 1
    assert item["distribution_defined"] is False


def test_jsd_symmetry_and_bounds():
    assert js_divergence({"a": 1}, {"a": 10}) == 0
    assert js_divergence({"a": 1}, {"b": 1}) == 1
    assert js_divergence({}, {"a": 1}) == 0
    assert js_divergence({"a": 3, "b": 2}, {"b": 5}) == pytest.approx(js_divergence({"b": 5}, {"a": 3, "b": 2}))


def test_static_buckets_keep_ambiguous_and_unmatched_messages(tmp_path):
    service = tmp_path / "a"
    service.mkdir()
    (service / "trie.json").write_text(json.dumps({"templates": [
        {"call_node_id": str(i), "raw_template": "request <*> complete", "static_count": 2}
        for i in [1, 2]
    ]}))
    catalog = StaticCatalog(tmp_path, ["a"])
    rows = [row(-1, message="request blue complete"), row(1, message="request red complete"),
            row(2, message="new failure")]
    item = summarize_logs(rows, catalog=catalog)["services"][0]
    assert item["rows_after"] == 2
    assert item["matched_rows_after"] == 1
    assert item["ambiguous_rows_after"] == 1
    assert item["scores"]["code_jsd"] < item["scores"]["text_jsd"]
    assert item["scores"]["code_jsd"] > 0


def test_missing_catalog_preserves_text_baseline():
    item = summarize_logs([row(-1), row(1, message="unexpected failure")])["services"][0]
    assert item["scores"]["code_change"] == item["scores"]["text_change"]


def test_ties_are_explicit_and_no_signal_is_not_an_alarm():
    summary = summarize_logs([row(-1, "b"), row(1, "b"), row(-1), row(1)])
    result = rank_services(summary)
    assert [r["tie_size"] for r in result["ranking"]] == [2, 2]
    assert apply_calibration(result, [0] * 30)["calibration"]["alarm"] is False


def test_calibration_uses_system_maximum_and_includes_ties():
    assert apply_calibration({"max_score": 1}, [1] * 30)["calibration"]["tail_fraction"] == 1
    assert apply_calibration({"max_score": 2}, [1] * 30)["calibration"]["alarm"] is True
    assert apply_calibration({"max_score": 2}, [1] * 10)["calibration"]["alarm"] is False


def test_near_equal_scores_use_disjoint_tie_groups_without_changing_scores_or_order():
    summary = summarize_logs([], candidate_services=["a", "b", "c"])
    scores = [1.5e-12, .75e-12, 0]
    for item, score in zip(summary["services"], scores, strict=True):
        item["scores"]["text_change"] = score
    result = rank_services(summary)
    assert [row["service"] for row in result["ranking"]] == ["a", "b", "c"]
    assert [row["score"] for row in result["ranking"]] == scores
    assert [row["tie_size"] for row in result["ranking"]] == [2, 2, 1]


def test_normalization_keeps_failure_semantics_and_masks_values():
    assert normalize_message("Failed to send to x@example.com, id=122") == "failed to send to <email>, id=<number>"


@pytest.mark.parametrize("value", [float("nan"), float("inf")])
def test_invalid_timestamps_fail(value):
    with pytest.raises(ValueError, match="finite"):
        summarize_logs([row(value)])
