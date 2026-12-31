"""Form a scoring view. No implicit promotions from patch evidence to cause."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def reviewed(report, review):
    """External contract. OR of nonempty sufficient sets, AND within each set."""
    if review is None:
        return "unknown", []
    if not isinstance(review, dict) or not all(isinstance(review.get(k), str) and review[k].strip()
                                               for k in ("contract", "source")):
        raise ValueError("A contract and independent evidence source are required")
    if review.get("snapshot") != report["snapshot"]:
        raise ValueError("Review and snapshots differ")
    old = {"before:" + d["id"] for d in report["declarations"]["before"]}
    post_only = {"after:" + id_ for k in ("inserted", "overload")
                 for id_ in report["unmatched"][k]}
    labels = review.get("minima")
    if not isinstance(labels, list) or not labels:
        raise ValueError("Empty or invalid minima")
    sets = []
    for group in labels:
        if not isinstance(group, list) or not group or not all(isinstance(x, str) for x in group):
            raise ValueError("Invalid sufficient set")
        members = frozenset(group)
        if len(members) != len(group) or not members <= old | post_only:
            raise ValueError("Repeated, unresolved or invalid reviewed target")
        if any(s <= members or members <= s for s in sets):
            raise ValueError("Expected distinct inclusion-minimal sets")
        sets.append(members)
    # A mixed conjunction cannot be solved by dropping the post-only member.
    feasible = [sorted(x.removeprefix("before:") for x in group) for group in sets if group <= old]
    if not feasible:
        return "outside_old_pool", []
    return ("mixed" if len(feasible) < len(sets) else "reviewed"), sorted(feasible)


def project(report, policy="reviewed", review=None):
    if report["schema"] != 1:
        raise ValueError("Unsupported mapping version")
    if report["errors"]:
        return "parse_error", []
    if policy == "reviewed":
        return reviewed(report, review)
    if review is not None or policy not in {"direct", "anchored", "partial"}:
        raise ValueError("Choose either reviewed targets or an explicit candidate policy")
    if report["state"] in {"unknown", "no_body_change", "partial"} and policy != "partial":
        return report["state"], []
    if report["candidates"]["insertion_only"] and policy == "direct":
        return "needs_gap_review", []
    ids = sorted(report["candidates"]["direct"] + report["candidates"]["insertion_only"])
    # The proxy requires *all* selected methods. It is not a family of proven minima.
    if not ids:
        return report["state"], []
    return "candidate_" + policy, [ids]


def prepare(incidents, policy):
    rows = {}
    for key, entry in sorted(incidents.items()):
        report, predictions = entry["mapping"], entry["prediction"]
        ids = {d["id"] for d in report["declarations"]["before"]}
        if not isinstance(predictions, list) or not all(isinstance(p, str) and p in ids for p in predictions):
            raise ValueError("Predictions must use exact IDs from the before tree")
        if len(predictions) != len(set(predictions)):
            raise ValueError("Duplicate predictions")
        review = entry.get("review")
        status, sets = project(report, policy, review)
        rows[key] = dict(prediction=predictions, status=status, sets=sets)
        if policy == "reviewed" and review:
            rows[key].update(contract=review["contract"], source=review["source"])
    return {"schema": "java-labels/1", "policy": policy, "incidents": rows}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("input", type=Path)
    cli.add_argument("--policy", choices=("reviewed", "direct", "anchored", "partial"), default="reviewed")
    args = cli.parse_args()
    print(json.dumps(prepare(json.loads(args.input.read_text()), args.policy), indent=2, sort_keys=True))
