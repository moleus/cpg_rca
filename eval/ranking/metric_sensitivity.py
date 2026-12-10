"""One fixed post-hoc check: remove metric-window scores using epsilon floors."""
from __future__ import annotations

import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path
from statistics import mean

from eval.ranking.metric_baseline import evaluate
from eval.ranking.prepare_rcaeval import sha256


def filter_floor(evidence: list[dict], candidates: list[str]):
    retained = defaultdict(list)
    removed = 0
    for metric in evidence:
        if "score" not in metric:
            continue
        if metric["std_before_ddof1"] <= metric["epsilon"]:
            removed += 1
        else:
            retained[metric["service"]].append(metric)
    services = []
    for service in sorted(candidates):
        candidates_here = retained[service]
        winner = min(candidates_here, key=lambda x: (-x["score"], x["metric"])) if candidates_here else None
        services.append({"service": service, "score": winner["score"] if winner else 0.0,
                         "eligible_metrics": len(candidates_here), "no_evidence": winner is None,
                         "winning_metric": winner})
    ordered = sorted(services, key=lambda x: (-x["score"], x["service"]))
    return {"ranks": [x["service"] for x in ordered], "services": services,
            "max_score": ordered[0]["score"] if ordered else 0.0,
            "removed_floor_metrics": removed}, removed


def tie_metrics(prediction: dict, truth: str):
    # Same anchored-group rule as src.online.service_ranking.score_tie_groups.
    ordered = sorted((x for x in prediction["services"] if x["score"] is not None),
                     key=lambda x: (-x["score"], x["service"]))
    names = [x["service"] for x in ordered]
    if truth not in names:
        return {"ac1_ties": 0.0, "ac3_ties": 0.0, "mrr_ties": 0.0, "tie_size": 0}
    index = names.index(truth)
    start = 0
    while start < len(ordered):
        stop = start + 1
        while stop < len(ordered) and ordered[start]["score"] - ordered[stop]["score"] <= 1e-12:
            stop += 1
        if start <= index < stop:
            ranks = range(start + 1, stop + 1)
            return {"ac1_ties": mean(rank <= 1 for rank in ranks),
                    "ac3_ties": mean(rank <= 3 for rank in ranks),
                    "mrr_ties": mean(1 / rank for rank in ranks), "tie_size": stop - start}
        start = stop
    raise AssertionError("Truth not assigned to a score group")


def validate_primary(primary_path: Path, expected_sha256: str, reference_primary: Path | None = None):
    """Allow only two provenance fields to differ from a hash-verified reference.

    Without an explicit reference, the original raw-file hash remains required.
    Canonical JSON comparison retains all other fields and distinguishes number
    and boolean values. It does not ignore new fields or nested provenance keys.
    """
    actual_sha256 = sha256(primary_path)
    reference_sha256 = sha256(reference_primary) if reference_primary is not None else None
    if reference_primary is not None and reference_sha256 != expected_sha256:
        raise ValueError("Reference primary prediction hash mismatch")
    if actual_sha256 != expected_sha256 and reference_primary is None:
        raise ValueError("Primary prediction hash mismatch; a verified --reference-primary is required")
    primary = json.loads(primary_path.read_text())
    if not isinstance(primary, dict):
        raise ValueError("Primary prediction must be a JSON object")
    validation = {
        "mode": "exact_raw_sha256",
        "primary_raw_sha256": actual_sha256,
        "expected_primary_raw_sha256": expected_sha256,
        "reference_primary_raw_sha256": reference_sha256,
        "ignored_metadata_fields": [],
        "changed_metadata_fields": [],
    }
    if actual_sha256 != expected_sha256:
        reference = json.loads(reference_primary.read_text())
        if not isinstance(reference, dict):
            raise ValueError("Reference primary prediction must be a JSON object")
        allowed = ("code_commit", "code_sha256")

        def compared_content(value):
            return json.dumps({key: child for key, child in value.items() if key not in allowed},
                              sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))

        if compared_content(primary) != compared_content(reference):
            raise ValueError("Primary prediction differs from the verified reference beyond allowed provenance fields")
        validation.update({
            "mode": "verified_reference_provenance_only",
            "ignored_metadata_fields": list(allowed),
            "changed_metadata_fields": [key for key in allowed if (key in primary) != (key in reference)
                                        or primary.get(key) != reference.get(key)],
        })
    return primary, validation


def run(primary_path: Path, evidence_path: Path, protocol_path: Path, output: Path,
        reference_primary: Path | None = None):
    protocol = json.loads(protocol_path.read_text())
    primary, primary_validation = validate_primary(primary_path, protocol["primary_predictions_sha256"], reference_primary)
    if sha256(evidence_path) != protocol["source_evidence_sha256"]:
        raise ValueError("Source evidence hash mismatch")
    candidate_services = primary["candidate_services"]
    primary_ids = {kind: {x["case_id"] for x in values} for kind, values in primary["predictions"].items()}
    predictions = {"evaluation": [], "calibration": []}
    seen = set()
    removed = 0
    no_evidence_services = 0
    with gzip.open(evidence_path, "rt") as stream:
        for line in stream:
            record = json.loads(line)
            case_id = record["case_id"]
            if case_id in seen:
                raise ValueError("Repeated evidence case")
            seen.add(case_id)
            kind = next((name for name, ids in primary_ids.items() if case_id in ids), None)
            if kind is None:
                raise ValueError("Evidence case not present in primary predictions")
            result, dropped = filter_floor(record["metrics"], candidate_services)
            result.update({"case_id": case_id, "rows": record["rows"]})
            predictions[kind].append(result)
            removed += dropped
            no_evidence_services += sum(x["no_evidence"] for x in result["services"])
    if seen != set.union(*primary_ids.values()):
        raise ValueError("Missing evidence case")
    for values in predictions.values():
        values.sort(key=lambda x: x["case_id"])
    result = {"method": "median_change_max_without_floor", "study_status": "post-hoc sensitivity diagnostic",
              "primary_predictions_sha256": sha256(primary_path), "source_evidence_sha256": sha256(evidence_path),
              "primary_validation": primary_validation,
              "protocol_sha256": sha256(protocol_path), "code_sha256": sha256(Path(__file__)),
              "candidate_services": candidate_services, "removed_metric_windows": removed,
              "service_windows_without_retained_metrics": no_evidence_services, "predictions": predictions}
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return {"predictions_sha256": sha256(output), "primary_validation": primary_validation, "removed_metric_windows": removed,
            "service_windows_without_retained_metrics": no_evidence_services}


def compare(primary_path: Path, variant_path: Path, answers_path: Path, output: Path):
    primary = json.loads(primary_path.read_text())
    variant = json.loads(variant_path.read_text())
    answers = [x for x in json.loads(answers_path.read_text())["answers"] if x["is_fault"]]
    rows = []
    result = {}
    for name, payload in (("primary", primary), ("without_floor", variant)):
        predictions = {p["case_id"]: p for p in payload["predictions"]["evaluation"]}
        scores = []
        for answer in answers:
            metrics = tie_metrics(predictions[answer["case_id"]], answer["root_cause_service"])
            scores.append(metrics)
            rows.append({"condition": name, "case_id": answer["case_id"], **metrics})
        result[name] = {"n": len(scores), "ac1_ties": mean(x["ac1_ties"] for x in scores),
                        "ac3_ties": mean(x["ac3_ties"] for x in scores),
                        "mrr_ties": mean(x["mrr_ties"] for x in scores),
                        "truth_in_nontrivial_tie": sum(x["tie_size"] > 1 for x in scores)}
    report = {"status": "One post-hoc sensitivity check; no parameter selection",
              "primary_predictions_sha256": sha256(primary_path), "variant_predictions_sha256": sha256(variant_path),
              "tie_rule": "anchored absolute tolerance1e-12; average metric over tied positions",
              "conditions": result, "cases": rows,
              "limits": ["Excluding all floor-active metrics also removes real changes after a constant baseline.",
                         "This check tests dependence on the numerical floor; it does not identify a better production formula.",
                         "The original primary predictions and evaluation are unchanged."]}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run_parser = commands.add_parser("run")
    for name in ("primary", "evidence", "protocol", "output"):
        run_parser.add_argument("--" + name, type=Path, required=True)
    run_parser.add_argument("--reference-primary", type=Path,
                            help="Frozen primary file whose raw SHA matches the protocol; permits only code_commit/code_sha256 changes")
    score_parser = commands.add_parser("evaluate")
    for name in ("primary", "variant", "answers", "output-dir"):
        score_parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "run":
        result = run(args.primary, args.evidence, args.protocol, args.output, args.reference_primary)
    else:
        deterministic = evaluate(args.variant, args.answers, args.output_dir / "evaluation.json")
        report_path = args.output_dir / "evaluation.json"
        report = json.loads(report_path.read_text())
        report["study_status"] = "post-hoc sensitivity diagnostic selected after the primary result"
        report["limits"] = [
            "Exactly one exclusion rule was selected after observing the primary result and frozen before variant scoring.",
            "No alternative epsilon, alternative exclusion, or label-tuned threshold was tried.",
            "Alarm uses maximum calibration score, not the empirical-tail threshold of the main log experiment.",
        ] + [text for text in report["limits"] if "No formula or threshold tuning" not in text]
        report_path.write_text(json.dumps(report, indent=2) + "\n")
        tied = compare(args.primary, args.variant, args.answers, args.output_dir / "comparison.json")
        result = {"deterministic": deterministic, "ties": tied}
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
