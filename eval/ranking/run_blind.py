"""Run frozen baselines. This command has no ground-truth input."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import platform
import resource
import subprocess
import time

from src.online.service_ranking import METHODS, StaticCatalog, apply_calibration, rank_services, summarize_logs


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_cases(directory, catalog, services, *, save_summaries):
    manifest = json.loads((directory / "manifest.json").read_text())
    results, input_hashes = {}, {}
    for case_id in manifest["case_ids"]:
        if Path(case_id).name != case_id:
            raise ValueError("Invalid case ID")
        path = directory / case_id / "logs.csv"
        start = time.perf_counter()
        with path.open(encoding="utf-8", newline="") as stream:
            summary = summarize_logs(csv.DictReader(stream), candidate_services=services,
                                     window_seconds=manifest["window_seconds"], catalog=catalog)
        ranks = {method: rank_services(summary, method) for method in METHODS}
        results[case_id] = {"methods": ranks, "wall_seconds": time.perf_counter() - start,
                            "rows": summary["used_rows"]}
        if save_summaries:
            results[case_id]["summary"] = summary
        input_hashes[case_id] = sha(path)
    return results, input_hashes


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--calibration", type=Path, required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--save-summaries", action="store_true")
    args = parser.parse_args(argv)
    started = time.perf_counter()
    manifest = json.loads((args.inputs / "manifest.json").read_text())
    services = sorted(set(manifest["candidate_services"]) | {"productcatalogservice"})
    catalog = StaticCatalog(args.artifacts, services)
    calibration, calibration_hashes = read_cases(args.calibration, catalog, services, save_summaries=False)
    maxima = {method: [case["methods"][method]["max_score"] for case in calibration.values()]
              for method in METHODS}
    results, inputs = read_cases(args.inputs, catalog, services, save_summaries=args.save_summaries)
    for case in results.values():
        for method in METHODS:
            case["methods"][method] = apply_calibration(case["methods"][method], maxima[method])
    payload = {
        "schema_version": 1, "protocol": "service-change-v1", "candidate_services": services,
        "case_ids": manifest["case_ids"], "input_sha256": inputs,
        "calibration_input_sha256": calibration_hashes, "calibration_maxima": maxima,
        "catalog_sha256": catalog.hashes, "predictions": results,
        "provenance": {
            "python": platform.python_version(), "platform": platform.platform(),
            "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
            "algorithm_sha256": sha(Path("src/online/service_ranking.py")),
            "runner_sha256": sha(Path(__file__)),
            "wall_seconds": time.perf_counter() - started,
            "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
            "rss_unit_note": "Linux ru_maxrss in KiB, multiplied by 1024",
            "calibration_and_evaluation_share_a_match_cache": True,
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"cases": len(results), "calibration_cases": len(calibration),
                      "wall_seconds": payload["provenance"]["wall_seconds"],
                      "peak_rss_bytes": payload["provenance"]["peak_rss_bytes"],
                      "output_sha256": sha(args.output)}))


if __name__ == "__main__":
    main()
