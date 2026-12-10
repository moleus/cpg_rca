"""Compare saved blind runs without using labels or runtime measurements."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


EXCLUDED_KEYS = frozenset({"provenance", "wall_seconds"})


def logical_payload(value):
    """Keep predictions, completion status, inputs, and calibration evidence."""
    if isinstance(value, dict):
        return {key: logical_payload(child) for key, child in value.items() if key not in EXCLUDED_KEYS}
    if isinstance(value, list):
        return [logical_payload(child) for child in value]
    return value


def compare(paths):
    if len(paths) < 2:
        raise ValueError("At least two saved runs are required")
    runs = []
    for path in paths:
        entry = {"path": str(path), "file_sha256": None, "logical_sha256": None}
        try:
            data = path.read_bytes()
            entry["file_sha256"] = hashlib.sha256(data).hexdigest()
            payload = json.loads(data)
            canonical = json.dumps(logical_payload(payload), sort_keys=True, ensure_ascii=False,
                                   separators=(",", ":"), allow_nan=False).encode()
            entry.update({"status": payload.get("status", "unknown"),
                          "logical_sha256": hashlib.sha256(canonical).hexdigest()})
        except Exception as error:
            entry.update({"status": "unavailable", "error_type": type(error).__name__})
        runs.append(entry)
    all_completed = all(run["status"] == "completed" for run in runs)
    hashes = [run["logical_sha256"] for run in runs]
    all_equal = all(hashes) and len(set(hashes)) == 1
    return {"schema_version": 1,
            "status": "incomplete" if not all_completed else "match" if all_equal else "mismatch",
            "all_completed": all_completed, "all_logical_payloads_equal": bool(all_equal),
            "excluded_keys": sorted(EXCLUDED_KEYS), "runs": runs}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predictions", nargs="+", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    report = compare(args.predictions)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "match" else 1


if __name__ == "__main__":
    raise SystemExit(main())
