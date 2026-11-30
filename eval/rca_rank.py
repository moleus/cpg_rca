"""Log-based retrieval and ranking for incident diagnosis. Standard library only."""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
from itertools import groupby
import json
import math
from pathlib import Path
import re

ERROR = re.compile(r"\b(error|errors|failed|failure|exception|timeout|fatal|panic|unavailable)\b", re.I)
FRAME = re.compile(r'^\s+(?:at\s+[\w.$<>:/+]+\s*\(|File "[^"]+",\s+line \d+)', re.M)
ID = re.compile(r"\b[\da-f]{8}(?:-[\da-f]{4}){3}-[\da-f]{12}\b|\b[\da-f]{16,}\b|\d+", re.I)
SIGNALS = ("error_change", "stack_change", "volume_change")
BASELINES = ("error_count", *SIGNALS, "volume_drop", "novel_error")

JAVA = re.compile(
    r"\b(?:TRACE|DEBUG|INFO|WARN|ERROR|FATAL)\b.*?---\s*\[[^]]+\]\s+([\w.$]+)\s*:\s*(.*)"
)
VERB = re.compile(r"^(GET|HEAD|PUT|POST|DELETE|PATCH)\s+(\S+)\s+(\d{3}|-)")
CALLER = re.compile(r"\bcaller=([^ ]+).*?\bmethod=([^ ]+)")
IDENT = re.compile(r"\b(?:[\da-fA-F]{8,}|[\w.+-]+@[\w.-]+|(?=\w*\d)[\w-]+|\w{26,})\b")
PUNCT = re.compile("[^A-Za-z#]+")
PREFIX = re.compile(r"^\[[^]]+\]\s*")


def template_key(message):
    """Coarse log class with bounded tokens; never serialize raw text."""
    first = message.split("\n", 1)[0].strip()
    if first[:1] == "{":
        try:
            event = json.loads(first)
            if isinstance(event, dict) and "msg" in event and "id" in event:
                return f"jsonid:{event['id']}"
        except (ValueError, TypeError):
            pass
    match = JAVA.search(first)
    logger = ""
    if match:
        logger, first = match.groups()
        first = PREFIX.sub("", first)
    match = VERB.match(first)
    if match:
        verb, path, status = match.groups()
        route = IDENT.sub("#", path.split("?", 1)[0])
        return f"http:{verb}/{route}/{status}"
    match = CALLER.search(first)
    if match:
        return "/".join(match.groups())
    words = PUNCT.sub(" ", IDENT.sub("#", first)).lower().split()[:5]
    return logger + " | " + " ".join(words)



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
    combined = defaultdict(float)
    for scores in channels:
        ordered = sorted(((s, v) for s, v in scores.items() if v > 0),
                         key=lambda item: (-item[1], item[0]))
        previous = None
        for position, (service, score) in enumerate(ordered, 1):
            if score != previous:
                rank = position
            combined[service] += 1 / (k + rank)
            previous = score
    return dict(combined)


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


def template_counts(observations):
    counts = defaultdict(Counter)
    for service, message, count in observations:
        if service and count > 0:
            templates = counts[service]
            if message:
                templates[template_key(message)] += count
    return counts


def template_witness(before, after):
    """Return one template witness and the exact share gap used to detect ties."""
    m, n = before.total(), after.total()
    if not m or not n:
        return None, "missing_window"
    if min(m, n) < 10:
        return None, "small_window"
    largest = -1
    score = 0.0
    winner = None
    tied = 0
    for template in before.keys() | after.keys():
        a, b = before[template], after[template]
        if a + b < 5:
            continue
        change = abs(b * m - a * n)
        score = max(score, abs(b / n - a / m))
        if change > largest:
            largest, winner, tied = change, template, 1
        elif change == largest:
            tied += 1
            winner = min(winner, template)
    if winner is None:
        return None, "small_template"
    if largest == 0:
        return None, "unchanged_share"
    a, b = before[winner], after[winner]
    witness = {
        "fingerprint": sha256(winner.encode()).hexdigest()[:16],
        "score": score,
        "direction": "increase" if b * m > a * n else "decrease",
        "before_count": a, "before_total": m,
        "after_count": b, "after_total": n,
        "templates_tied": tied,
    }
    return (Fraction(largest) / Fraction(m * n), witness), None


def template_evidence(before, after, limit):
    left, right = template_counts(before), template_counts(after)
    rejected = Counter()
    changes = []
    for service in sorted(left.keys() | right.keys()):
        change, reason = template_witness(left[service], right[service])
        if reason:
            rejected[reason] += 1
            continue
        gap, witness = change
        if len(service) <= 128:
            witness["service"] = service
        else:
            witness["service_sha256"] = sha256(service.encode()).hexdigest()
        changes.append((gap, witness))
    changes.sort(key=lambda pair: pair[0], reverse=True)
    candidates = []
    tied_at_budget = False
    budget = min(limit, 5)
    for _, group in groupby(changes, key=lambda pair: pair[0]):
        peers = [witness for _, witness in group]
        if len(candidates) + len(peers) > budget:
            tied_at_budget = len(candidates) < budget
            break
        rank = len(candidates) + 1
        for witness in peers:
            candidates.append({"rank": rank, **witness})
    return {"limit": budget, "candidates": candidates, "positive_services": len(changes),
            "abstentions": dict(sorted(rejected.items())), "tied_at_budget": tied_at_budget}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="JSON with before/after [service, message, count] rows")
    parser.add_argument("--window-seconds", type=int, required=True, help="duration of each equal window")
    parser.add_argument("--limit", type=int, default=5, help="strict candidate budget")
    parser.add_argument("--template-evidence", action="store_true",
                        help="include an independent, bounded ranking by within-service log mix")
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
    result = {"candidates": selected, "tied_at_budget": tied_at_budget,
              "score_semantics": "inspection priority", "scored_services": len(rows)}
    if args.template_evidence:
        result["template_evidence"] = template_evidence(data["before"], data["after"], args.limit)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
