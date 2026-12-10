"""Run frozen baselines. This command has no ground-truth input."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import platform
import resource
import signal
import subprocess
import time

from src.online.service_ranking import METHODS, StaticCatalog, apply_calibration, rank_services, summarize_logs


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def safe_error(error):
    """Keep a bounded error message without a traceback or an OS file path."""
    message = error.strerror if isinstance(error, OSError) else str(error)
    return {"type": type(error).__name__, "message": " ".join(str(message or "").split())[:300]}


def read_manifest(directory):
    manifest = json.loads((directory / "manifest.json").read_text())
    case_ids = manifest["case_ids"]
    if not isinstance(case_ids, list) or not case_ids:
        raise ValueError("A case manifest must contain a nonempty case ID list")
    if any(not isinstance(case_id, str) or Path(case_id).name != case_id
           or case_id in ("", ".", "..") for case_id in case_ids):
        raise ValueError("Invalid case ID")
    if len(set(case_ids)) != len(case_ids):
        raise ValueError("Duplicate case ID")
    if manifest.get("n_cases", len(case_ids)) != len(case_ids):
        raise ValueError("Manifest case count does not match its case IDs")
    if not isinstance(manifest["window_seconds"], int) or manifest["window_seconds"] <= 0:
        raise ValueError("Window seconds must be a positive integer")
    services = manifest["candidate_services"]
    if not isinstance(services, list) or any(not isinstance(service, str) or not service for service in services):
        raise ValueError("Candidate services must be a list of nonempty names")
    return manifest


def read_cases(directory, catalog, services, *, save_summaries, manifest=None, on_case=None):
    manifest = manifest if manifest is not None else read_manifest(directory)
    results, input_hashes = {}, {}
    for case_id in manifest["case_ids"]:
        path = directory / case_id / "logs.csv"
        start = time.perf_counter()
        try:
            input_hashes[case_id] = sha(path)
            with path.open(encoding="utf-8", newline="") as stream:
                summary = summarize_logs(csv.DictReader(stream), candidate_services=services,
                                         window_seconds=manifest["window_seconds"], catalog=catalog)
            if {item["service"] for item in summary["services"]} != set(services):
                raise ValueError("A log service is outside the fixed candidate universe")
            ranks = {method: rank_services(summary, method) for method in METHODS}
            result = {"status": "completed", "methods": ranks, "rows": summary["used_rows"]}
            if save_summaries:
                result["summary"] = summary
        except Exception as error:
            result = {"status": "failed", "methods": {}, "error": safe_error(error)}
        result["wall_seconds"] = time.perf_counter() - start
        results[case_id] = result
        if on_case is not None:
            on_case(case_id, result, input_hashes.get(case_id))
    return results, input_hashes


def completion(cases):
    return {"expected_cases": len(cases),
            **{name + "_cases": sum(case["status"] == name for case in cases.values())
               for name in ("completed", "failed", "pending")}}


def write_json_atomic(path, payload):
    """Stream JSON to a sibling file. Replace the output only after success."""
    temporary = path.with_name(path.name + ".part")
    with temporary.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
    temporary.replace(path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--calibration", type=Path, required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--save-summaries", action="store_true")
    args = parser.parse_args(argv)
    started = time.perf_counter()
    payload = {
        "schema_version": 1, "protocol": "service-change-v1", "status": "running",
        "expected_methods": list(METHODS), "candidate_services": [], "case_ids": [],
        "input_sha256": {}, "calibration_input_sha256": {},
        "calibration_maxima": {method: [] for method in METHODS},
        "calibration": {"status": "pending", "case_ids": [], "cases": {}, **completion({})},
        "catalog_sha256": {}, "predictions": {}, "evaluation_completion": completion({}),
        "provenance": {
            "python": platform.python_version(), "platform": platform.platform(),
            "rss_unit_note": "Linux ru_maxrss in KiB, multiplied by 1024",
            "internal_measurement_scope": "Main computation through payload construction; final JSON serialization is excluded. Use eval.measure_command for full process wall time and sampled process-tree RSS.",
            "calibration_and_evaluation_share_a_match_cache": True,
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)

    def write_payload():
        payload["provenance"]["wall_seconds"] = time.perf_counter() - started
        payload["provenance"]["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        write_json_atomic(args.output, payload)

    try:
        repo = Path(__file__).resolve().parents[2]
        payload["provenance"].update({
            "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip(),
            "algorithm_sha256": sha(repo / "src/online/service_ranking.py"),
            "matcher_sha256": sha(repo / "src/online/trie_matcher.py"),
            "runner_sha256": sha(Path(__file__)),
        })
        manifest = read_manifest(args.inputs)
        if args.inputs.resolve() == args.calibration.resolve():
            raise ValueError("Calibration and evaluation must use separate input directories")
        services = sorted(set(manifest["candidate_services"]) | {"productcatalogservice"})
        payload["candidate_services"] = services
        payload["case_ids"] = manifest["case_ids"]
        payload["predictions"] = {case_id: {"status": "pending", "methods": {}}
                                  for case_id in manifest["case_ids"]}
        payload["evaluation_completion"] = completion(payload["predictions"])
        calibration_manifest = read_manifest(args.calibration)
        if calibration_manifest["window_seconds"] != manifest["window_seconds"]:
            raise ValueError("Calibration and evaluation window sizes differ")
        if set(calibration_manifest["candidate_services"]) | {"productcatalogservice"} != set(services):
            raise ValueError("Calibration and evaluation candidate universes differ")
        calibration_ids = calibration_manifest["case_ids"]
        calibration_info = payload["calibration"]
        calibration_info.update({"status": "running", "case_ids": calibration_ids,
                                 "cases": {case_id: {"status": "pending"} for case_id in calibration_ids}})
        calibration_info.update(completion(calibration_info["cases"]))
        catalog = StaticCatalog(args.artifacts, services)
        payload["catalog_sha256"] = catalog.hashes

        def on_calibration(case_id, result, input_hash):
            calibration_info["cases"][case_id] = {key: value for key, value in result.items() if key != "methods"}
            if input_hash is not None:
                payload["calibration_input_sha256"][case_id] = input_hash
            calibration_info.update(completion(calibration_info["cases"]))
            calibration_info["status"] = (
                "incomplete" if calibration_info["failed_cases"] else
                "running" if calibration_info["pending_cases"] else "completed"
            )
            if result["status"] == "completed":
                for method in METHODS:
                    payload["calibration_maxima"][method].append(result["methods"][method]["max_score"])

        read_cases(args.calibration, catalog, services, save_summaries=False,
                   manifest=calibration_manifest, on_case=on_calibration)
        calibration_complete = calibration_info["status"] == "completed"

        def on_evaluation(case_id, result, input_hash):
            if result["status"] == "completed":
                try:
                    for method in METHODS:
                        if calibration_complete:
                            result["methods"][method] = apply_calibration(
                                result["methods"][method], payload["calibration_maxima"][method],
                            )
                            result["methods"][method]["calibration"].update({
                                "status": "completed", "expected_n": len(calibration_ids),
                            })
                        else:
                            result["methods"][method]["calibration"] = {
                                "status": "incomplete", "n": calibration_info["completed_cases"],
                                "expected_n": len(calibration_ids), "alpha": .05,
                                "tail_fraction": None, "alarm": None,
                                "guarantee": "Calibration was not applied because some reference cases failed.",
                            }
                except Exception as error:
                    result = {"status": "failed", "methods": {}, "error": safe_error(error),
                              "wall_seconds": result["wall_seconds"]}
            payload["predictions"][case_id] = result
            if input_hash is not None:
                payload["input_sha256"][case_id] = input_hash
            payload["evaluation_completion"] = completion(payload["predictions"])

        read_cases(args.inputs, catalog, services, save_summaries=args.save_summaries,
                   manifest=manifest, on_case=on_evaluation)
        payload["status"] = (
            "completed" if calibration_complete and not payload["evaluation_completion"]["failed_cases"]
            else "incomplete"
        )
    except Exception as error:
        payload["run_error"] = safe_error(error)
        payload["status"] = "incomplete"
    except (KeyboardInterrupt, SystemExit) as error:
        payload["run_error"] = safe_error(error)
        payload["status"] = "incomplete"
        if isinstance(error, SystemExit) and error.code in (None, 0):
            raise SystemExit(1) from error
        raise
    finally:
        if payload["status"] == "running":
            payload["status"] = "incomplete"
        if payload["calibration"]["status"] in ("pending", "running"):
            payload["calibration"]["status"] = "incomplete"
        # Serialize once, including all completed, failed, and pending cases.
        # A forced process kill cannot run this handler.
        write_payload()
    print(json.dumps({"status": payload["status"], "evaluation": payload["evaluation_completion"],
                      "calibration_cases": payload["calibration"]["expected_cases"],
                      "calibration_completed": payload["calibration"]["completed_cases"],
                      "wall_seconds": payload["provenance"]["wall_seconds"],
                      "peak_rss_bytes": payload["provenance"]["peak_rss_bytes"],
                      "output_sha256": sha(args.output)}))
    return 0 if payload["status"] == "completed" else 1


if __name__ == "__main__":
    def handle_termination(signum, _frame):
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, handle_termination)
    raise SystemExit(main())
