"""Run the frozen secondary Drain3 control. There is no label input."""

from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
import csv
import hashlib
import importlib.metadata
import inspect
import json
import math
from pathlib import Path
import platform
import resource
import subprocess
import time

from drain3 import TemplateMiner
from drain3.template_miner_config import TemplateMinerConfig

from eval.ranking.run_blind import completion, read_manifest, safe_error, sha
from src.online.service_ranking import (
    apply_calibration, js_divergence, normalize_message, rank_services, summarize_logs,
)


METHODS = ("drain_jsd", "drain_change")
PROTOCOL_COMMIT = "2690a15"


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def cluster_snapshot(miner):
    return [{"cluster_id": c.cluster_id, "training_size": c.size, "template": c.get_template()}
            for c in sorted(miner.drain.clusters, key=lambda cluster: cluster.cluster_id)]


def frozen_buckets(before, after):
    """Train on before only. Match both sides without changing cluster state."""
    miner = TemplateMiner(config=TemplateMinerConfig())
    started = time.perf_counter()
    for text in before:
        miner.add_log_message(text)
    training_seconds = time.perf_counter() - started
    model = cluster_snapshot(miner)
    frozen_sha = hashlib.sha256(canonical(model)).hexdigest()
    counts = [Counter(before), Counter(after)]
    buckets = [Counter(), Counter()]
    matched_rows = [0, 0]
    matches = {}
    started = time.perf_counter()
    for side, counter in enumerate(counts):
        for text, count in sorted(counter.items()):
            if text not in matches:
                # The default is full_search_strategy="never". No add call occurs here.
                cluster = miner.match(text)
                matches[text] = cluster.cluster_id if cluster is not None else None
            cluster_id = matches[text]
            bucket = f"cluster:{cluster_id}" if cluster_id is not None else "text:" + text
            buckets[side][bucket] += count
            matched_rows[side] += count * (cluster_id is not None)
    matching_seconds = time.perf_counter() - started
    after_sha = hashlib.sha256(canonical(cluster_snapshot(miner))).hexdigest()
    if after_sha != frozen_sha:
        raise AssertionError("Drain cluster state changed during frozen matching")
    assert sum(buckets[0].values()) == len(before)
    assert sum(buckets[1].values()) == len(after)
    return buckets, {
        "training_rows": len(before), "clusters": model,
        "model_sha256_before_match": frozen_sha, "model_sha256_after_match": after_sha,
        "frozen_model_unchanged": True,
        "matched_rows_before": matched_rows[0], "matched_rows_after": matched_rows[1],
        "unmatched_rows_before": len(before) - matched_rows[0],
        "unmatched_rows_after": len(after) - matched_rows[1],
        "bucket_counts_before": dict(sorted(buckets[0].items())),
        "bucket_counts_after": dict(sorted(buckets[1].items())),
        "training_seconds": training_seconds, "matching_seconds": matching_seconds,
    }


def summarize_drain(rows, services, window_seconds):
    # This supplies the unchanged volume formula and evidence/count fields.
    summary = summarize_logs(rows, candidate_services=services, window_seconds=window_seconds)
    if {s["service"] for s in summary["services"]} != set(services):
        raise ValueError("An observed service is outside the fixed candidate universe")
    text = {s: [[], []] for s in services}
    for row in rows:
        timestamp = float(row["timestamp"])
        if not math.isfinite(timestamp):
            raise ValueError("Log timestamps must be finite")
        if -window_seconds <= timestamp < window_seconds:
            text[row["container_name"]][int(timestamp >= 0)].append(normalize_message(row["message"]))
    models = {}
    for service in summary["services"]:
        name = service["service"]
        counts, model = frozen_buckets(*text[name])
        divergence = js_divergence(*counts)
        volume = service["scores"]["volume_change"]
        service["scores"] = {"drain_jsd": divergence, "volume_change": volume,
                             "drain_change": divergence + volume}
        service["drain_matched_rows_before"] = model["matched_rows_before"]
        service["drain_matched_rows_after"] = model["matched_rows_after"]
        service["drain_cluster_count"] = len(model["clusters"])
        service["limits"] = [x for x in service["limits"] if "static catalog" not in x]
        service["limits"].append("Learned log clusters are not source CALL matches or causal paths.")
        models[name] = model
    summary["protocol_version"] = "secondary-drain-defaults-v1"
    summary["limits"] = [
        "This is a post-hoc secondary control with fixed defaults and no parameter search.",
        "Models are trained separately on each service's before window only.",
        "Unknown messages retain their normalized text bucket. No rows are dropped.",
        "The supplied boundary is not detected. Scores are not root-cause probabilities.",
        "No source code, CALL matching, agent answer, or fault label is used.",
    ]
    return summary, models


def rank_drain(summary, method):
    # Reuse the primary rank order and tie policy without changing its method registry.
    helper_method = {"drain_jsd": "text_jsd", "drain_change": "text_change"}[method]
    helper_input = deepcopy(summary)
    for service in helper_input["services"]:
        service["scores"][helper_method] = service["scores"][method]
    result = rank_services(helper_input, helper_method)
    result["method"] = method
    by_service = {s["service"]: s for s in summary["services"]}
    for row in result["ranking"]:
        row["why"].pop("matched_rows_after", None)
        row["why"].pop("ambiguous_rows_after", None)
        row["why"]["drain_matched_rows_after"] = by_service[row["service"]]["drain_matched_rows_after"]
        row["why"]["drain_cluster_count"] = by_service[row["service"]]["drain_cluster_count"]
    return result


def run_case(path, services, window_seconds):
    start = time.perf_counter()
    cpu_start = time.process_time()
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    summary, models = summarize_drain(rows, services, window_seconds)
    return {"status": "completed", "methods": {m: rank_drain(summary, m) for m in METHODS},
            "rows": summary["used_rows"], "summary": summary, "drain_models": models,
            "wall_seconds": time.perf_counter() - start, "cpu_seconds": time.process_time() - cpu_start}


def package_provenance():
    import drain3
    directory = Path(drain3.__file__).parent
    versions = {name: importlib.metadata.version(name) for name in ("drain3", "jsonpickle", "cachetools")}
    if versions != {"drain3": "0.9.11", "jsonpickle": "1.5.1", "cachetools": "4.2.1"}:
        raise ValueError("Install the pinned requirements-drain.txt versions")
    return {
        "versions": versions, "configuration": vars(TemplateMinerConfig()),
        "match_signature": str(inspect.signature(TemplateMiner.match)),
        "installed_source_sha256": {p.relative_to(directory).as_posix(): sha(p)
                                    for p in sorted(directory.rglob("*.py"))},
        "persistence": None, "local_ini_loaded": False,
        "official_source_commit": "78d3cae4bcac329c4e4f275d416562e10c5c446e",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--calibration", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    started, cpu_started = time.perf_counter(), time.process_time()
    payload = {"schema_version": 1, "protocol": "secondary-drain-defaults-v1", "status": "running",
               "expected_methods": list(METHODS), "candidate_services": [], "case_ids": [],
               "input_sha256": {}, "calibration_input_sha256": {}, "predictions": {},
               "calibration_maxima": {m: [] for m in METHODS},
               "calibration": {"status": "pending", "case_ids": [], "cases": {}, **completion({})},
               "evaluation_completion": completion({}), "provenance": {}}
    try:
        repo = Path(__file__).resolve().parents[2]
        payload["provenance"] = {
            "python": platform.python_version(), "platform": platform.platform(),
            "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip(),
            "protocol_commit": PROTOCOL_COMMIT, "protocol_sha256": sha(Path(__file__).with_name("drain_protocol.md")),
            "runner_sha256": sha(Path(__file__)),
            "primary_algorithm_sha256": sha(repo / "src/online/service_ranking.py"),
            "primary_io_helper_sha256": sha(repo / "eval/ranking/run_blind.py"),
            "package": package_provenance(), "ground_truth_read": False,
            "label": "Secondary post-hoc ablation; not a new preregistered primary result.",
        }
        manifest, calibration = read_manifest(args.inputs), read_manifest(args.calibration)
        if args.inputs.resolve() == args.calibration.resolve():
            raise ValueError("Evaluation and calibration directories must differ")
        services = sorted(set(manifest["candidate_services"]) | {"productcatalogservice"})
        if set(services) != set(calibration["candidate_services"]) | {"productcatalogservice"}:
            raise ValueError("Candidate universes differ")
        window = manifest["window_seconds"]
        if window != calibration["window_seconds"]:
            raise ValueError("Window sizes differ")
        payload["candidate_services"], payload["case_ids"] = services, manifest["case_ids"]
        payload["predictions"] = {cid: {"status": "pending", "methods": {}} for cid in manifest["case_ids"]}
        payload["calibration"]["case_ids"] = calibration["case_ids"]
        payload["calibration"]["cases"] = {cid: {"status": "pending", "methods": {}} for cid in calibration["case_ids"]}
        for phase, directory, source_manifest, target, hashes in (
            ("calibration", args.calibration, calibration, payload["calibration"]["cases"], payload["calibration_input_sha256"]),
            ("evaluation", args.inputs, manifest, payload["predictions"], payload["input_sha256"]),
        ):
            for cid in source_manifest["case_ids"]:
                path = directory / cid / "logs.csv"
                try:
                    hashes[cid] = sha(path)
                    result = run_case(path, services, window)
                    if phase == "calibration":
                        for method in METHODS:
                            payload["calibration_maxima"][method].append(result["methods"][method]["max_score"])
                    elif payload["calibration"]["status"] == "completed":
                        for method in METHODS:
                            result["methods"][method] = apply_calibration(result["methods"][method], payload["calibration_maxima"][method])
                            result["methods"][method]["calibration"].update({"status": "completed", "expected_n": len(calibration["case_ids"])})
                    else:
                        for method in METHODS:
                            result["methods"][method]["calibration"] = {"status": "incomplete", "alarm": None, "tail_fraction": None}
                except Exception as error:
                    result = {"status": "failed", "methods": {}, "error": safe_error(error)}
                target[cid] = result
            if phase == "calibration":
                payload["calibration"].update(completion(target))
                payload["calibration"]["status"] = "completed" if all(x["status"] == "completed" for x in target.values()) else "incomplete"
            else:
                payload["evaluation_completion"] = completion(target)
        payload["status"] = "completed" if payload["calibration"]["status"] == "completed" and not payload["evaluation_completion"]["failed_cases"] else "incomplete"
    except Exception as error:
        payload["status"] = "incomplete"
        payload["run_error"] = safe_error(error)
    finally:
        payload["evaluation_completion"] = completion(payload["predictions"])
        payload["calibration"].update(completion(payload["calibration"]["cases"]))
        payload["provenance"].update({
            "wall_seconds": time.perf_counter() - started, "cpu_seconds": time.process_time() - cpu_started,
            "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
            "rss_unit_note": "Linux ru_maxrss in KiB multiplied by1024. Measured before JSON output serialization; the process peak can rise during serialization.",
        })
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"status": payload["status"], "evaluation": payload["evaluation_completion"],
                      "calibration": payload["calibration"]["status"],
                      "wall_seconds": payload["provenance"]["wall_seconds"],
                      "peak_rss_bytes": payload["provenance"]["peak_rss_bytes"], "output_sha256": sha(args.output)}))
    return int(payload["status"] != "completed")


if __name__ == "__main__":
    raise SystemExit(main())
