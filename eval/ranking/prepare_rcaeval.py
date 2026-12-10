"""Create equal-width log windows without exposing source case names or labels.

This module reads a source manifest and puts answers outside the blind task tree.
The source revision and hashes are fixed by the manifest. No ranking is performed.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

import pandas as pd


SCHEMA_VERSION = 1
CASE_PATTERN = re.compile(r"re[123](?:ob|ss|tt)_[A-Za-z0-9_-]+")
FORBIDDEN_KEYS = {"source_case", "root_cause_service", "fault", "fault_type", "repetition", "kind", "inject_time"}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_blind(value, path: str = "$") -> None:
    """Reject answer-bearing case identifiers and known label fields.

    Service names in real messages are evidence and are intentionally allowed.
    This is an instruction boundary, not a filesystem sandbox for an agent.
    """
    if isinstance(value, dict):
        for key, child in value.items():
            if key in FORBIDDEN_KEYS:
                raise ValueError(f"Answer field at {path}.{key}")
            validate_blind(child, f"{path}.{key}")
    elif isinstance(value, (list, tuple)):
        for i, child in enumerate(value):
            validate_blind(child, f"{path}[{i}]")
    elif isinstance(value, str) and CASE_PATTERN.search(value):
        raise ValueError(f"Source case identifier at {path}")


def make_task_ids(cases: list[str], namespace: str) -> dict[tuple[str, str], str]:
    keys = [(case, kind) for case in sorted(cases) for kind in ("fault", "healthy")]
    keys.sort(key=lambda pair: hashlib.sha256(f"{namespace}:{pair[0]}:{pair[1]}".encode()).hexdigest())
    return {key: f"case_{i:04d}" for i, key in enumerate(keys, 1)}


def window(df: pd.DataFrame, boundary: int, half: int) -> pd.DataFrame:
    result = df.loc[(df.timestamp >= boundary - half) & (df.timestamp < boundary + half),
                    ["timestamp", "container_name", "message"]].copy()
    result["timestamp"] = result["timestamp"].astype("int64") - boundary
    result = result.reset_index(drop=True)
    for column in ("container_name", "message"):
        result[column] = result[column].astype(str)
    return result


def period_coverage(frame: pd.DataFrame) -> dict:
    result = {}
    for period, selected in (("before", frame.loc[frame.timestamp < 0]), ("after", frame.loc[frame.timestamp >= 0])):
        result[period] = {
            "rows": len(selected),
            "first_timestamp": int(selected.timestamp.min()) if len(selected) else None,
            "last_timestamp": int(selected.timestamp.max()) if len(selected) else None,
            "service_counts": dict(sorted(Counter(selected.container_name).items())),
        }
    return result


def validated_cases(manifest_path: Path, data_root: Path):
    source = json.loads(manifest_path.read_text())
    files = {item["path"]: item for item in source["files"]}
    if len(files) != len(source["files"]):
        raise ValueError("Repeated source file path")
    for relative, expected in files.items():
        path = (data_root / relative).resolve()
        if not path.is_relative_to(data_root.resolve()):
            raise ValueError("Unsafe source path")
        if path.stat().st_size != expected["bytes"] or sha256(path) != expected["sha256"]:
            raise ValueError(f"Source hash mismatch: {relative}")
    case_index = pd.read_parquet(data_root / "cases.parquet")
    cases = case_index.loc[case_index.dataset == source["cohort"]].sort_values("case")
    expected_cases = sorted({path.split("/")[0] for path in files if path.endswith("/logs.parquet")})
    if sorted(cases.case) != expected_cases:
        raise ValueError("Manifest does not contain every case in the selected cohort")
    return source, cases


def prepare_calibration(manifest_path: Path, data_root: Path, output: Path,
                        validation_path: Path, half: int = 120, offset: int = -600) -> dict:
    """Export early pre-injection windows in a separate calibration tree.

    Default intervals are [-720,-480) for calibration, [-480,-240) for the
    healthy control, and [-120,120) for the incident, relative to injection.
    No event is shared between these intervals. The calibration task identifier
    does not reveal the paired evaluation identifier or the source case.
    """
    if half <= 0 or offset + half > -480:
        raise ValueError("Calibration window overlaps the default healthy control")
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f"Calibration output must be empty: {output}")
    if validation_path.resolve().is_relative_to(output.resolve()):
        raise ValueError("Calibration validation must be outside the blind tree")
    source, cases = validated_cases(manifest_path, data_root)
    order = sorted(cases.case, key=lambda x: hashlib.sha256(f"calibration-v1:{source['cohort']}:{x}".encode()).hexdigest())
    ids = {case: f"calibration_{i:04d}" for i, case in enumerate(order, 1)}
    candidates = set()
    records, validation = [], []
    for row in cases.to_dict(orient="records"):
        case = row["case"]
        df = pd.read_parquet(data_root / case / "logs.parquet")
        candidates.update(df.container_name.astype(str))
        boundary = int(row["inject_time"]) + offset
        if int(row["time_start"]) > boundary - half or int(row["time_end"]) < boundary + half - 1:
            raise ValueError(f"Recording does not cover calibration window: {case}")
        frame = window(df, boundary, half)
        if frame.empty:
            raise ValueError(f"Empty calibration window: {case}")
        validate_blind(frame.message.tolist())
        records.append((ids[case], frame))
        validation.append({"case_id": ids[case], "source_case": case,
                           "window_start": boundary - half, "window_end_exclusive": boundary + half,
                           "inject_time": int(row["inject_time"]), "rows": len(frame),
                           "declared_source_start": int(row["time_start"]),
                           "declared_source_end": int(row["time_end"]),
                           "observed_source_start": int(df.timestamp.min()),
                           "observed_source_end": int(df.timestamp.max()),
                           "first_observed_offset": int(frame.timestamp.min()),
                           "last_observed_offset": int(frame.timestamp.max())})
    output.mkdir(parents=True, exist_ok=True)
    candidate_services = sorted(candidates)
    for task_id, frame in sorted(records, key=lambda x: x[0]):
        folder = output / task_id
        folder.mkdir()
        frame.to_csv(folder / "logs.csv", index=False, lineterminator="\n")
        frame.to_parquet(folder / "logs.parquet", index=False, compression="zstd")
        report = {
            "schema_version": SCHEMA_VERSION, "case_id": task_id,
            "window_seconds": half, "timestamp_unit": "seconds_relative_to_boundary",
            "window": {"start_inclusive": -half, "end_exclusive": half, "boundary": 0},
            "rows_before": int((frame.timestamp < 0).sum()), "rows_after": int((frame.timestamp >= 0).sum()),
            "services": sorted(set(frame.container_name)), "coverage": period_coverage(frame),
            "candidate_services": candidate_services,
            "files": {"logs": "logs.parquet", "logs_csv": "logs.csv"},
            "data_sha256": {"logs": sha256(folder / "logs.parquet"), "logs_csv": sha256(folder / "logs.csv")},
            "limits": ["These are pre-injection calibration windows, separate from evaluation controls.",
                       "No injection at the boundary does not guarantee absence of unrelated faults."],
        }
        validate_blind(report)
        (folder / "metadata.json").write_text(json.dumps(report, indent=2) + "\n")
    public = {"schema_version": SCHEMA_VERSION, "system": "Online Boutique", "role": "calibration",
              "case_ids": sorted(ids.values()), "n_cases": len(ids),
              "candidate_services": candidate_services, "window_seconds": half}
    validate_blind(public)
    (output / "manifest.json").write_text(json.dumps(public, indent=2) + "\n")
    validation_path.parent.mkdir(parents=True, exist_ok=True)
    validation_path.write_text(json.dumps({"source_manifest_sha256": sha256(manifest_path),
                                           "calibration_windows": validation}, indent=2) + "\n")
    return public


def prepare(manifest_path: Path, data_root: Path, output: Path, answers_path: Path,
            validation_path: Path, half: int = 120, healthy_offset: int = -360) -> dict:
    if half <= 0 or healthy_offset + half >= -half:
        raise ValueError("Healthy and incident windows must be positive-width, disjoint, and before injection")
    output = output.resolve()
    if answers_path.resolve().is_relative_to(output) or validation_path.resolve().is_relative_to(output):
        raise ValueError("Answers and source validation must be outside the blind tree")
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f"Blind output must be empty: {output}")
    source, cases = validated_cases(manifest_path, data_root)
    cohort = source["cohort"]
    expected_cases = list(cases.case)
    ids = make_task_ids(expected_cases, f"cpg-rca-ranking-v1:{cohort}")
    frames = {}
    validation, answers, reports = [], [], []
    candidates = set()
    for record in cases.to_dict(orient="records"):
        case = record["case"]
        df = pd.read_parquet(data_root / case / "logs.parquet")
        if list(df.columns) != ["timestamp", "container_name", "message"] or df.isna().any().any():
            raise ValueError(f"Unexpected schema or null values: {case}")
        if len(df) != record["n_logs"]:
            raise ValueError(f"Row count mismatch: {case}")
        injection = int((data_root / case / "inject_time.txt").read_text().strip())
        if injection != record["inject_time"]:
            raise ValueError(f"Injection metadata mismatch: {case}")
        candidates.update(df.container_name.astype(str))
        source_min, source_max = int(df.timestamp.min()), int(df.timestamp.max())
        for kind, offset in (("fault", 0), ("healthy", healthy_offset)):
            boundary = injection + offset
            if int(record["time_start"]) > boundary - half or int(record["time_end"]) < boundary + half - 1:
                raise ValueError(f"Recording does not cover requested window: {case}/{kind}")
            task_id = ids[case, kind]
            frame = window(df, boundary, half)
            if frame.empty:
                raise ValueError(f"Empty window: {case}/{kind}")
            validate_blind(frame.message.tolist())
            frames[task_id] = frame
            reports.append({
                "schema_version": SCHEMA_VERSION,
                "case_id": task_id,
                "window_seconds": half,
                "timestamp_unit": "seconds_relative_to_boundary",
                "window": {"start_inclusive": -half, "end_exclusive": half, "boundary": 0},
                "rows_before": int((frame.timestamp < 0).sum()),
                "rows_after": int((frame.timestamp >= 0).sum()),
                "services": sorted(set(frame.container_name)),
                "coverage": period_coverage(frame),
                "files": {"logs": "logs.parquet", "logs_csv": "logs.csv"},
                "limits": [
                    "Timestamps have one-second precision; tied timestamps do not establish event order.",
                    "No request or trace key is supplied. Absence of log lines does not prove a service is healthy.",
                    "The boundary is supplied; this task tests localization, not detection of incident onset.",
                    "A window can contain no injected fault. An empty ranking is allowed.",
                ],
            })
            answers.append({
                "case_id": task_id,
                "is_fault": kind == "fault",
                "root_cause_service": record["root_cause_service"] if kind == "fault" else None,
                "source_case": case,
                "group": f"{record['root_cause_service']}:{record['fault']}",
                "repetition": int(record["repetition"]),
                "fault": record["fault"] if kind == "fault" else None,
            })
            validation.append({
                "case_id": task_id, "source_case": case, "kind": kind,
                "source_rows": len(df), "source_min_timestamp": source_min,
                "source_max_timestamp": source_max, "inject_time": injection,
                "declared_source_start": int(record["time_start"]),
                "declared_source_end": int(record["time_end"]),
                "boundary": boundary, "window_start": boundary - half,
                "window_end_exclusive": boundary + half,
                "before_injection": boundary + half <= injection,
            })
    candidate_services = sorted(candidates)
    output.mkdir(parents=True, exist_ok=True)
    for report in sorted(reports, key=lambda x: x["case_id"]):
        task_id = report["case_id"]
        folder = output / task_id
        folder.mkdir()
        frame = frames[task_id]
        frame.to_csv(folder / "logs.csv", index=False, lineterminator="\n")
        frame.to_parquet(folder / "logs.parquet", index=False, compression="zstd")
        report["candidate_services"] = candidate_services
        report["data_sha256"] = {name: sha256(folder / filename) for name, filename in report["files"].items()}
        validate_blind(report)
        (folder / "metadata.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    public = {
        "schema_version": SCHEMA_VERSION, "system": "Online Boutique",
        "case_ids": sorted(frames), "n_cases": len(frames),
        "candidate_services": candidate_services, "window_seconds": half,
        "case_schema": "Each case has logs.parquet, logs.csv, and metadata.json; timestamps are relative to boundary 0.",
    }
    validate_blind(public)
    (output / "manifest.json").write_text(json.dumps(public, indent=2) + "\n")
    answers_path.parent.mkdir(parents=True, exist_ok=True)
    answers_path.write_text(json.dumps({"schema_version": SCHEMA_VERSION, "answers": sorted(answers, key=lambda x: x["case_id"])}, indent=2) + "\n")
    validation_path.parent.mkdir(parents=True, exist_ok=True)
    validation_path.write_text(json.dumps({
        "source_manifest_sha256": sha256(manifest_path), "cohort": cohort,
        "selected_injections": len(cases), "healthy_windows": len(cases),
        "families": len({(x['root_cause_service'], x['fault']) for x in cases.to_dict(orient='records')}),
        "candidate_services": candidate_services,
        "source_rows": int(cases.n_logs.sum()),
        "window_rows": sum(len(x) for x in frames.values()),
        "source_bytes": sum(x['bytes'] for x in source['files']),
        "windows": validation,
    }, indent=2) + "\n")
    return public


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--answers", type=Path, required=True)
    parser.add_argument("--validation", type=Path, required=True)
    parser.add_argument("--window-seconds", type=int, default=120)
    parser.add_argument("--healthy-offset", type=int, default=-360)
    parser.add_argument("--calibration-output", type=Path)
    parser.add_argument("--calibration-validation", type=Path)
    args = parser.parse_args(argv)
    if args.calibration_output:
        if not args.calibration_validation:
            parser.error("--calibration-validation is required with --calibration-output")
        if args.window_seconds != 120 or args.healthy_offset != -360:
            parser.error("Separate calibration currently requires the fixed 120-second window protocol")
        public_trees = [args.output.resolve(), args.calibration_output.resolve()]
        private_files = [args.answers.resolve(), args.validation.resolve(), args.calibration_validation.resolve()]
        if any(path.is_relative_to(tree) for path in private_files for tree in public_trees):
            parser.error("Answers and source validation must stay outside both blind trees")
    print(json.dumps(prepare(args.manifest, args.data_root, args.output, args.answers, args.validation,
                             args.window_seconds, args.healthy_offset)))
    if args.calibration_output:
        print(json.dumps(prepare_calibration(args.manifest, args.data_root, args.calibration_output,
                                             args.calibration_validation)))


if __name__ == "__main__":
    main()
