"""Log-based retrieval and ranking for incident diagnosis. Standard library only."""
import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import re

ERROR = re.compile(r"\b(error|errors|failed|failure|exception|timeout|fatal|panic|unavailable)\b", re.I)
FRAME = re.compile(r'^\s+(?:at\s+[\w.$<>:/+]+\s*\(|File "[^"]+",\s+line \d+)', re.M)
ID = re.compile(r"\b[\da-f]{8}(?:-[\da-f]{4}){3}-[\da-f]{12}\b|\b[\da-f]{16,}\b|\d+", re.I)
SIGNALS = ("error_change", "stack_change", "volume_change")
BASELINES = ("error_count", *SIGNALS, "volume_drop", "novel_error")


def profiles(before, after):
    """Build per-service features from (service, message, count) rows in equal windows."""
    result = defaultdict(lambda: {"before": 0, "after": 0, "errors_before": 0,
                                  "errors_after": 0, "stacks_before": 0, "stacks_after": 0,
                                  "novel_errors": 0})
    seen = set()
    for side, observations in (("before", before), ("after", after)):
        for service, message, count in observations:
            if not service or count <= 0:
                continue
            row = result[service]
            row[side] += count
            message = message or ""
            stack = bool(FRAME.search(message))
            error = stack or bool(ERROR.search(message))
            row[f"errors_{side}"] += count * error
            row[f"stacks_{side}"] += count * stack
            if error:
                signature = service, ID.sub("#", message.splitlines()[0].casefold())
                if side == "before":
                    seen.add(signature)
                elif signature not in seen:
                    row["novel_errors"] += count
    return dict(result)


def log_scores(rows):
    scores = {name: {} for name in BASELINES}
    for service, row in rows.items():
        before, after = row["before"], row["after"]
        err_before, err_after = row["errors_before"], row["errors_after"]
        scores["error_count"][service] = err_after
        # The rate is conditional on emitted logs. require a positive count delta too
        # so identical errors cannot look novel solely because info logs disappeared.
        scores["error_change"][service] = max(0, err_after - err_before) * max(
            0, err_after / max(1, after) - err_before / max(1, before))
        scores["stack_change"][service] = max(0, row["stacks_after"] - row["stacks_before"])
        # Positive evidence starts at 20 baseline rows, reducing small-count noise.
        scores["volume_change"][service] = abs(after - before) / math.sqrt(max(1, before + after))
        scores["volume_drop"][service] = max(0, 1 - after / before) if before >= 20 else 0
        scores["novel_error"][service] = row["novel_errors"] / max(1, after)
    return scores


def fuse(channels, k=60):
    """Reciprocal rank fusion, using shared ranks for ties and omitting zero votes."""
    votes = defaultdict(list)
    for scores in channels:
        ordered = sorted(((s, v) for s, v in scores.items() if v > 0),
                         key=lambda item: (-item[1], item[0]))
        previous = None
        for position, (service, score) in enumerate(ordered, 1):
            if score != previous:
                rank = position
            votes[service].append(1 / (k + rank))
            previous = score
    return {service: math.fsum(terms) for service, terms in votes.items()}


def ranked(scores):
    """Groups preserve uncertainty when scores are tied at an inspection boundary."""
    ordered = sorted(((s, v) for s, v in scores.items() if v > 0),
                     key=lambda item: (-item[1], item[0]))
    groups = []
    for service, score in ordered:
        if not groups or groups[-1]["score"] != score:
            groups.append({"score": score, "services": []})
        groups[-1]["services"].append(service)
    return groups


def rank_bounds(scores, target):
    """Return possible rank interval, or None when the target has no evidence."""
    value = scores.get(target, 0)
    if value <= 0:
        return None
    return 1 + sum(v > value for v in scores.values()), sum(v >= value for v in scores.values())


def inspect(row, evidence, service, limit):
    votes = [name for name in SIGNALS if evidence[name].get(service, 0) > 0]
    if "stack_change" in votes:
        check = "Inspect the first owned stack frame in the incident build and its original exception."
    elif row["after"] < row["before"] and "volume_change" in votes:
        check = "Compare incoming request volume and collector health against the baseline window."
    else:
        check = "Inspect a newly increased error and correlate an example request across its RPC."
    return {"service": service, "signals": votes, "observed_counts": row,
            "next_check": check, "window_seconds": limit}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="JSON with before/after [service, message, count] rows")
    parser.add_argument("--window-seconds", type=int, required=True, help="duration of each equal window")
    parser.add_argument("--limit", type=int, default=5, help="strict candidate budget")
    args = parser.parse_args()
    if args.window_seconds <= 0 or args.limit <= 0:
        parser.error("window and limit must be positive")
    data = json.loads(args.input.read_text(encoding="utf-8"))
    rows = profiles(data["before"], data["after"])
    evidence = log_scores(rows)
    groups = ranked(fuse(evidence[s] for s in SIGNALS))
    selected = []
    tied_at_budget = False
    for group in groups:
        if len(selected) + len(group["services"]) > args.limit:
            tied_at_budget = len(selected) < args.limit
            break
        selected.extend(inspect(rows[s], evidence, s, args.window_seconds) for s in group["services"])
    print(json.dumps({"candidates": selected, "tied_at_budget": tied_at_budget,
        "score_semantics": "inspection priority", "scored_services": len(rows)}, indent=2))


if __name__ == "__main__":
    main()
