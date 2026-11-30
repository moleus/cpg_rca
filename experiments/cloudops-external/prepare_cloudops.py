"""Re-materialize reduced inputs from the pinned Cloud-OpsBench revision."""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

from cloudops_replay import REF, git_sha, keep_signal
from two_probe import PROBE_TYPES

BASE = f"https://raw.githubusercontent.com/LLM4Ops/Cloud-OpsBench/{REF}"
BROAD_PROBES = {"pods", "endpoints"}


def get(path, expected, local):
    if local is not None:
        payload = (local / path).read_bytes()
    else:
        for attempt in range(3):
            try:
                with urllib.request.urlopen(f"{BASE}/{path}", timeout=60) as response:
                    payload = response.read()
                break
            except (TimeoutError, urllib.error.URLError):
                if attempt == 2:
                    raise
                time.sleep(2**attempt)
    if git_sha(payload) != expected:
        raise ValueError(f"Git blob ID mismatch: {path}")
    return json.loads(payload)


def get_broad_responses(cache):
    result = {}
    for key, body in cache.items():
        tool, _, encoded = key.partition(":")
        if tool != "GetResources":
            continue
        args = json.loads(encoded)
        if args == {
            "resource_type": args.get("resource_type"), "name": "", "namespace": "train-ticket",
        } and args["resource_type"] in BROAD_PROBES:
            result[key] = body
    if len(result) != len(BROAD_PROBES):
        raise ValueError("Both broad probes must be present in cache")
    return result


def two_probe_responses(cache, namespace):
    results = {}
    for key, body in cache.items():
        tool, _, encoded = key.partition(":")
        if tool in {"GetAlerts", "GetErrorLogs"}:
            results[key] = body
        if tool != "GetResources":
            continue
        args = json.loads(encoded)
        if args == {
            "resource_type": args.get("resource_type"), "name": "", "namespace": namespace,
        } and args["resource_type"] in PROBE_TYPES:
            results[key] = body
    return results


def emit(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def fetch_case(scope, versions, output, local, audit_train):
    prefix = f"benchmark/{scope}"
    id_ = scope.rsplit("/", 1)[-1]
    alert = get(f"{prefix}/raw_data/alert.json", versions["alert_sha"], local)
    milestone = get(f"process-label/{scope}/milestone.json", versions["milestone_sha"], local)
    folder = Path(scope).parent
    emit(output / "action-inputs" / folder / f"case-{id_}.json", {
        "ref": REF, "scope": scope, "alert_sha": versions["alert_sha"],
        "milestone_sha": versions["milestone_sha"], "alert": alert, "milestone": milestone,
    })
    boutique = scope.startswith("boutique/codedefect/")
    cache = None
    if boutique or audit_train:
        cache = get(f"{prefix}/tool_cache.json", versions["cache_sha"], local)
    if boutique:
        metadata = get(f"{prefix}/metadata.json", versions["meta_sha"], local)
        emit(output / "inputs" / f"case-{id_}.json", {
            "id": id_, "ref": REF, "meta_sha": versions["meta_sha"], "cache_sha": versions["cache_sha"],
            "meta": metadata, "signals": {key: value for key, value in cache.items() if keep_signal(key)},
        })
    elif audit_train:
        emit(output / "action-probes" / folder / f"case-{id_}.json", {
            "ref": REF, "scope": scope, "cache_sha": versions["cache_sha"],
            "responses": get_broad_responses(cache),
        })
    if audit_train:
        namespace = "boutique" if boutique else "train-ticket"
        emit(output / "two-probe-inputs" / folder / f"case-{id_}.json", {
            "ref": REF, "scope": scope, "cache_sha": versions["cache_sha"],
            "responses": two_probe_responses(cache, namespace),
        })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source", type=Path, help="Local Cloud-OpsBench checkout")
    parser.add_argument("--audit-train-cache", action="store_true")
    parser.add_argument("--jobs", type=int, default=8, choices=range(1, 17))
    args = parser.parse_args()
    manifest = json.loads(Path(__file__).with_name("source-manifest.json").read_bytes())
    if manifest["ref"] != REF:
        raise ValueError("Manifest must pin the same release as the evaluator")
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as executor:
        tasks = [executor.submit(
            fetch_case, scope, versions, args.output, args.source, args.audit_train_cache
        ) for scope, versions in manifest["cases"].items()]
        for future in concurrent.futures.as_completed(tasks):
            future.result()
    print(f"Verified files for {len(tasks)} cases at {REF}")


if __name__ == "__main__":
    main()
