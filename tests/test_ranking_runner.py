import json
from pathlib import Path

import pytest

from eval.ranking import run_blind
from eval.ranking.compare_runs import compare, main as compare_main
from src.online.service_ranking import METHODS


def input_tree(root, case_ids, *, invalid=()):
    root.mkdir()
    (root / "manifest.json").write_text(json.dumps({
        "case_ids": case_ids, "n_cases": len(case_ids),
        "candidate_services": ["a"], "window_seconds": 120,
    }))
    for case_id in set(case_ids):
        folder = root / case_id
        folder.mkdir()
        timestamp = "invalid" if case_id in invalid else "1"
        (folder / "logs.csv").write_text(
            "timestamp,container_name,message\n-1,a,request complete\n"
            f"{timestamp},a,request failed\n"
        )
    return root


def options(tmp_path, *, failed_evaluation=(), failed_calibration=()):
    inputs = input_tree(tmp_path / "inputs", ["one", "two", "three"], invalid=failed_evaluation)
    calibration = input_tree(tmp_path / "calibration", ["cal_one", "cal_two"], invalid=failed_calibration)
    output = tmp_path / "synthetic_run.json"
    argv = ["--inputs", str(inputs), "--calibration", str(calibration),
            "--artifacts", str(tmp_path / "artifacts"), "--output", str(output)]
    return argv, output


def test_case_failure_is_saved_and_later_cases_run_without_repeated_payload_writes(tmp_path, monkeypatch):
    argv, output = options(tmp_path, failed_evaluation={"two"})
    writes = []
    open_path = Path.open

    def record_write(path, mode="r", *args, **kwargs):
        if path.name == output.name + ".part" and "w" in mode:
            writes.append(path)
        return open_path(path, mode, *args, **kwargs)

    monkeypatch.setattr(Path, "open", record_write)
    assert run_blind.main(argv) == 1
    payload = json.loads(output.read_text())
    assert payload["status"] == "incomplete"
    assert payload["evaluation_completion"] == {
        "expected_cases": 3, "completed_cases": 2, "failed_cases": 1, "pending_cases": 0,
    }
    assert payload["predictions"]["one"]["status"] == "completed"
    assert payload["predictions"]["two"]["status"] == "failed"
    assert payload["predictions"]["two"]["methods"] == {}
    assert payload["predictions"]["two"]["error"]["type"] == "ValueError"
    assert payload["predictions"]["three"]["status"] == "completed"
    assert len(writes) == 1


def test_streamed_json_preserves_the_previous_serializer_bytes(tmp_path):
    payload = {"message": "Ошибка: café", "values": [None, True, 0, 1.5, 1e-12],
               "nested": {"items": ["first", "second"], "empty": {}}}
    path = tmp_path / "output.json"
    run_blind.write_json_atomic(path, payload)
    expected = (json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
    assert path.read_bytes() == expected
    assert not path.with_name(path.name + ".part").exists()


def test_streamed_json_error_preserves_the_existing_output(tmp_path):
    path = tmp_path / "output.json"
    previous = b'{"previous": true}\n'
    path.write_bytes(previous)
    with pytest.raises(ValueError):
        run_blind.write_json_atomic(path, {"written_prefix": [1, 2, 3], "invalid": float("nan")})
    assert path.read_bytes() == previous


def test_calibration_failure_does_not_apply_a_smaller_reference_set(tmp_path, monkeypatch):
    argv, output = options(tmp_path, failed_calibration={"cal_two"})

    def reject_partial_calibration(*_args, **_kwargs):
        raise AssertionError("Partial calibration must not be used")

    monkeypatch.setattr(run_blind, "apply_calibration", reject_partial_calibration)
    assert run_blind.main(argv) == 1
    payload = json.loads(output.read_text())
    assert payload["calibration"]["status"] == "incomplete"
    assert payload["calibration"]["expected_cases"] == 2
    assert payload["calibration"]["completed_cases"] == 1
    assert payload["calibration"]["failed_cases"] == 1
    for result in payload["predictions"].values():
        assert result["status"] == "completed"
        for method in METHODS:
            calibration = result["methods"][method]["calibration"]
            assert calibration["status"] == "incomplete"
            assert calibration["n"] == 1 and calibration["expected_n"] == 2
            assert calibration["alarm"] is None
            assert calibration["tail_fraction"] is None


@pytest.mark.parametrize("interrupt", [KeyboardInterrupt, SystemExit])
def test_interrupt_saves_completed_and_pending_cases_in_final_payload(tmp_path, monkeypatch, interrupt):
    argv, output = options(tmp_path)
    summarize = run_blind.summarize_logs
    calls = 0

    def interrupt_second_evaluation(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 4:  # Two calibration cases and one completed evaluation case.
            raise interrupt()
        return summarize(*args, **kwargs)

    monkeypatch.setattr(run_blind, "summarize_logs", interrupt_second_evaluation)
    with pytest.raises(interrupt) as stopped:
        run_blind.main(argv)
    if interrupt is SystemExit:
        assert stopped.value.code != 0
    payload = json.loads(output.read_text())
    assert payload["status"] == "incomplete"
    assert payload["run_error"]["type"] == interrupt.__name__
    assert payload["evaluation_completion"] == {
        "expected_cases": 3, "completed_cases": 1, "failed_cases": 0, "pending_cases": 2,
    }
    assert payload["predictions"]["one"]["status"] == "completed"
    assert payload["predictions"]["two"]["status"] == "pending"
    assert payload["predictions"]["three"]["status"] == "pending"


def test_complete_blind_runs_keep_all_calibration_cases_and_match_logically(tmp_path):
    argv, output = options(tmp_path)
    assert run_blind.main(argv) == 0
    payload = json.loads(output.read_text())
    assert payload["status"] == "completed"
    assert payload["evaluation_completion"] == {
        "expected_cases": 3, "completed_cases": 3, "failed_cases": 0, "pending_cases": 0,
    }
    assert payload["calibration"]["completed_cases"] == payload["calibration"]["expected_cases"] == 2
    for result in payload["predictions"].values():
        for method in METHODS:
            calibration = result["methods"][method]["calibration"]
            assert calibration["status"] == "completed"
            assert calibration["n"] == calibration["expected_n"] == 2
            assert isinstance(calibration["alarm"], bool)
    other_output = tmp_path / "synthetic_repeat.json"
    assert run_blind.main([*argv[:-1], str(other_output)]) == 0
    assert compare([output, other_output])["status"] == "match"


def test_duplicate_calibration_ids_fail_with_an_explicit_incomplete_report(tmp_path):
    argv, output = options(tmp_path)
    manifest_path = tmp_path / "calibration" / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["case_ids"] = ["cal_one", "cal_one"]
    manifest_path.write_text(json.dumps(manifest))
    assert run_blind.main(argv) == 1
    payload = json.loads(output.read_text())
    assert payload["status"] == payload["calibration"]["status"] == "incomplete"
    assert payload["run_error"] == {"type": "ValueError", "message": "Duplicate case ID"}
    assert all(case["status"] == "pending" for case in payload["predictions"].values())


def test_error_message_has_no_traceback_or_os_path():
    error = FileNotFoundError(2, "No such file or directory", "/hidden/location/logs.csv")
    assert run_blind.safe_error(error) == {"type": "FileNotFoundError", "message": "No such file or directory"}
    assert len(run_blind.safe_error(ValueError("x\n" * 400))["message"]) <= 300


def saved_run(path, *, score=1, seconds=1, status="completed"):
    path.write_text(json.dumps({
        "status": status, "provenance": {"wall_seconds": seconds, "peak_rss_bytes": seconds * 1024},
        "predictions": {"one": {"wall_seconds": seconds, "methods": {"text_change": {
            "ranking": [{"service": "a", "score": score}],
        }}}},
    }))
    return path


def test_repeat_comparison_ignores_only_runtime_data_and_saves_hashes(tmp_path):
    first = saved_run(tmp_path / "first.json", seconds=1)
    second = saved_run(tmp_path / "second.json", seconds=2)
    output = tmp_path / "comparison.json"
    assert compare_main(["--predictions", str(first), str(second), "--output", str(output)]) == 0
    report = json.loads(output.read_text())
    assert report["status"] == "match"
    assert report["runs"][0]["file_sha256"] != report["runs"][1]["file_sha256"]
    assert report["runs"][0]["logical_sha256"] == report["runs"][1]["logical_sha256"]


def test_repeat_comparison_fails_for_a_changed_ranking(tmp_path):
    first = saved_run(tmp_path / "first.json", score=1)
    second = saved_run(tmp_path / "second.json", score=2)
    output = tmp_path / "comparison.json"
    assert compare_main(["--predictions", str(first), str(second), "--output", str(output)]) == 1
    assert json.loads(output.read_text())["status"] == "mismatch"


@pytest.mark.parametrize("other", ["missing", "incomplete"])
def test_repeat_comparison_does_not_pass_for_a_missing_or_incomplete_run(tmp_path, other):
    first = saved_run(tmp_path / "first.json")
    second = tmp_path / "second.json"
    if other == "incomplete":
        saved_run(second, status="incomplete")
    report = compare([first, second])
    assert report["status"] == "incomplete"
    assert report["all_completed"] is False
