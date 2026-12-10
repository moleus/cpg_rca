import json
from pathlib import Path
import subprocess
import sys

import pytest

from eval.ranking.score_agents import score_trial, validate_response


def test_unknown_is_not_a_healthy_diagnosis_or_missing_response():
    response = {"case_id": "case_1", "incident_detected": "unknown", "summary": "Insufficient evidence", "ranking": []}
    packet = {"case_id": "case_1", "candidate_services": ["a"]}
    assert validate_response(response, packet) == []
    result = score_trial(response, packet, {"is_fault": False, "root_cause_service": None}, [])
    assert result["available"] is True
    assert result["incident_detected"] == "unknown"


def test_unknown_citation_invalidates_trial_without_removing_it():
    response = {"case_id": "case_1", "incident_detected": True, "summary": "Evidence",
                "ranking": [{"service": "a", "evidence_ids": ["log_missing"], "reason": "Changed",
                             "gaps": ["No trace"], "next_checks": ["Inspect trace"]}]}
    packet = {"case_id": "case_1", "candidate_services": ["a"]}
    errors = validate_response(response, packet)
    assert errors
    result = score_trial(response, packet, {"is_fault": True, "root_cause_service": "a"}, errors)
    assert result["ac1"] == 0
    assert result["available"] is True
    assert result["valid"] is False


def cli_inputs(tmp_path, labels):
    selection = tmp_path / "selection.json"
    selection.write_text(json.dumps({"case_ids": [label["case_id"] for label in labels]}))
    answers = tmp_path / "synthetic_labels.json"
    answers.write_text(json.dumps({"answers": labels}))
    packets = tmp_path / "packets"
    for condition in ("logs", "code"):
        folder = packets / condition
        folder.mkdir(parents=True)
        for label in labels:
            case_id = label["case_id"]
            (folder / f"{case_id}.json").write_text(json.dumps({
                "case_id": case_id, "candidate_services": ["a"],
                "evidence": [{"evidence_id": "service_a"}],
            }))
    responses = tmp_path / "responses"
    responses.mkdir()
    output = tmp_path / "report.json"
    argv = ["--packets", str(packets), "--responses", str(responses),
            "--answers", str(answers), "--selection", str(selection), "--output", str(output)]
    return argv, responses, output


def run_cli(argv, output):
    result = subprocess.run([sys.executable, "-m", "eval.ranking.score_agents", *argv],
                            cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True, timeout=10)
    assert result.returncode == 0, result.stderr
    return json.loads(output.read_text())


@pytest.mark.parametrize("fault_flags", [[], [True], [False], [True, False]])
def test_cli_keeps_all_missing_responses_and_empty_groups(tmp_path, fault_flags):
    labels = [{"case_id": f"case_{i}", "is_fault": flag, "root_cause_service": "a" if flag else None}
              for i, flag in enumerate(fault_flags)]
    argv, _, output = cli_inputs(tmp_path, labels)
    report = run_cli(argv, output)
    for condition in ("logs", "code"):
        result = report["aggregate"][condition]
        assert result["trials"] == result["missing_responses"] == len(labels)
        assert result["valid_trials"] == result["attempted_trials_observed"] == 0
        assert result["ac1"] == result["ac3"] == result["mrr"] == (0 if any(fault_flags) else None)
        assert result["median_wall_seconds"] is None
        assert result["control_incident_false"] == result["control_unknown"] == 0
        assert result["control_unavailable_decisions"] == fault_flags.count(False)
        if not labels:
            assert result["median_input_bytes"] is None
        assert set(report["per_case"][condition]) == {label["case_id"] for label in labels}
    assert report["execution"]["contexts_planned"] == 2 * len(labels)
    assert report["execution"]["contexts_attempted"] == 0
    assert report["execution"]["contexts_attempt_unobserved"] == 2 * len(labels)
    assert report["paired_valid_cases"] == 0
    assert report["paired_rankings_equal"] is None


def save_valid_response(responses):
    path = responses / "logs_case_1.json"
    path.write_text(json.dumps({
        "case_id": "case_1", "incident_detected": True, "summary": "The count changed.",
        "ranking": [{"service": "a", "evidence_ids": ["service_a"], "reason": "The count changed.",
                     "gaps": ["No trace is available."], "next_checks": ["Inspect the affected request."]}],
    }))
    return path


@pytest.mark.parametrize("timing_key", ["elapsed_wall_seconds", "elapsed_seconds"])
def test_cli_one_case_accepts_both_timing_schemas_and_keeps_the_missing_pair(tmp_path, timing_key):
    argv, responses, output = cli_inputs(tmp_path, [{"case_id": "case_1", "is_fault": True, "root_cause_service": "a"}])
    path = save_valid_response(responses)
    path.with_suffix(".timing.json").write_text(json.dumps({timing_key: 12.5}))
    report = run_cli(argv, output)
    assert report["aggregate"]["logs"]["ac1"] == 1
    assert report["aggregate"]["logs"]["median_wall_seconds"] == 12.5
    assert report["per_case"]["logs"]["case_1"]["timing_status"] == "valid"
    assert report["aggregate"]["code"]["trials"] == 1
    assert report["aggregate"]["code"]["valid_trials"] == 0
    assert report["aggregate"]["code"]["ac1"] == 0
    assert report["aggregate"]["code"]["median_wall_seconds"] is None
    assert report["execution"]["contexts"] == report["execution"]["contexts_attempted"] == 1
    assert report["execution"]["contexts_planned"] == 2
    assert report["execution"]["contexts_attempt_unobserved"] == 1
    assert report["paired_rankings_equal"] is None


@pytest.mark.parametrize("timing_text", ['{"elapsed_seconds": "invalid"}', '{"other": 10}', 'invalid json'])
def test_cli_invalid_timing_does_not_discard_a_valid_answer(tmp_path, timing_text):
    argv, responses, output = cli_inputs(tmp_path, [{"case_id": "case_1", "is_fault": True, "root_cause_service": "a"}])
    path = save_valid_response(responses)
    path.with_suffix(".timing.json").write_text(timing_text)
    report = run_cli(argv, output)
    trial = report["per_case"]["logs"]["case_1"]
    assert trial["valid"] is True
    assert trial["ac1"] == 1
    assert trial["attempt_observed"] is True
    assert trial["wall_seconds"] is None
    assert trial["timing_status"] == "invalid"
    assert trial["timing_errors"]
    assert report["aggregate"]["logs"]["median_wall_seconds"] is None
