"""Rank services for investigation from a change in their logs.

These are fixed, transparent baselines. Scores measure observed log evidence.
The error_count baseline counts after-window errors; other scores measure change.
They are not probabilities of a root cause. Labels are never an input.
"""

from __future__ import annotations

from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
from typing import Iterable, Mapping

from src.online.trie_matcher import ServiceTrieMatcher


ERROR_PATTERN = re.compile(
    r"\b(error|exception|failed|failure|fatal|panic|unavailable|timeout|"
    r"timed out|refused|traceback)\b", re.IGNORECASE
)
UUID_PATTERN = re.compile(r"\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b", re.I)
EMAIL_PATTERN = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
HEX_PATTERN = re.compile(r"\b0x[0-9a-f]+\b", re.I)
NUMBER_PATTERN = re.compile(r"\d+")
METHODS = (
    "error_count", "error_rate_excess", "new_error_rate", "volume_change",
    "text_jsd", "text_change", "code_jsd", "code_change",
)
PROTOCOL_VERSION = "service-change-v1"
TIE_ABS_TOLERANCE = 1e-12


def normalize_message(message: str) -> str:
    """Remove variable IDs without removing words that describe a failure."""
    text = UUID_PATTERN.sub("<id>", str(message))
    text = EMAIL_PATTERN.sub("<email>", text)
    text = HEX_PATTERN.sub("<hex>", text)
    return " ".join(NUMBER_PATTERN.sub("<number>", text).lower().split())


def evidence_id(service: str, message: str) -> str:
    value = service + "\0" + normalize_message(message)
    return "log_" + hashlib.sha256(value.encode()).hexdigest()[:16]


def js_divergence(before: Mapping[str, int], after: Mapping[str, int]) -> float:
    """Jensen-Shannon divergence in bits. Undefined empty sides return zero.

    Missing emissions are measured by volume_change, not by an invented
    probability distribution. The report exposes whether this value is defined.
    """
    total_before, total_after = sum(before.values()), sum(after.values())
    if not total_before or not total_after:
        return 0.0
    value = 0.0
    for key in sorted(before.keys() | after.keys()):
        p, q = before.get(key, 0) / total_before, after.get(key, 0) / total_after
        mean = (p + q) / 2
        if p:
            value += 0.5 * p * math.log2(p / mean)
        if q:
            value += 0.5 * q * math.log2(q / mean)
    return max(0.0, min(1.0, value))


class StaticCatalog:
    """Keep every candidate. A miss remains a text bucket, never disappears."""

    def __init__(self, artifacts: Path | None, services: Iterable[str]):
        self.matchers = {}
        self.hashes = {}
        self.cache: dict[tuple[str, str], tuple[str, ...]] = {}
        if artifacts is None:
            return
        for service in sorted(set(services)):
            if Path(service).name != service or service in ("", ".", ".."):
                raise ValueError(f"Invalid service name: {service!r}")
            path = artifacts / service / "trie.json"
            if path.is_file():
                self.matchers[service] = ServiceTrieMatcher(path)
                self.hashes[service] = hashlib.sha256(path.read_bytes()).hexdigest()

    def candidates(self, service: str, message: str) -> tuple[str, ...]:
        key = service, message
        if key not in self.cache:
            matcher = self.matchers.get(service)
            self.cache[key] = tuple(sorted(matcher.match_call_node_ids(message))) if matcher else ()
        return self.cache[key]


def summarize_logs(
    rows: Iterable[Mapping], *, boundary: float = 0, window_seconds: int = 120,
    candidate_services: Iterable[str] = (), catalog: StaticCatalog | None = None,
) -> dict:
    """Compare equal windows [boundary-W,boundary) and [boundary,boundary+W)."""
    if window_seconds <= 0 or not math.isfinite(boundary):
        raise ValueError("A finite boundary and a positive window are required")
    raw: dict[str, list[Counter]] = {s: [Counter(), Counter()] for s in candidate_services}
    used = excluded = 0
    for row in rows:
        service, message = str(row["container_name"]), str(row["message"])
        timestamp = float(row["timestamp"])
        if not math.isfinite(timestamp):
            raise ValueError("Log timestamps must be finite")
        offset = timestamp - boundary
        if not -window_seconds <= offset < window_seconds:
            excluded += 1
            continue
        if not service or service != service.strip():
            raise ValueError("Each row needs a nonempty service name without outer whitespace")
        periods = raw.setdefault(service, [Counter(), Counter()])
        periods[int(offset >= 0)][message] += 1
        used += 1
    services = []
    for service, periods in sorted(raw.items()):
        text_counts, code_counts = [Counter(), Counter()], [Counter(), Counter()]
        errors, matched, ambiguous = [0, 0], [0, 0], [0, 0]
        for period, counts in enumerate(periods):
            for message, count in counts.items():
                normalized = normalize_message(message)
                text_counts[period][normalized] += count
                errors[period] += count * bool(ERROR_PATTERN.search(message))
                candidates = catalog.candidates(service, message) if catalog else ()
                code_key = "calls:" + ",".join(candidates) if candidates else "text:" + normalized
                code_counts[period][code_key] += count
                matched[period] += count * bool(candidates)
                ambiguous[period] += count * (len(candidates) > 1)
        n0, n1 = map(lambda c: sum(c.values()), periods)
        new_errors = sum(count for text, count in text_counts[1].items()
                         if text not in text_counts[0] and ERROR_PATTERN.search(text))
        volume_log = abs(math.log((n1 + 1) / (n0 + 1)))
        volume = min(1.0, volume_log / math.log(4)) if max(n0, n1) >= 20 else 0.0
        text_jsd = js_divergence(*text_counts)
        code_jsd = js_divergence(*code_counts)
        scores = {
            "error_count": float(errors[1]),
            "error_rate_excess": max(0.0, (errors[1] + .5) / (n1 + 1)
                                      - (errors[0] + .5) / (n0 + 1)) if n0 and n1 else 0.0,
            "new_error_rate": new_errors / n1 if n0 >= 20 and n1 else 0.0,
            "volume_change": volume,
            "text_jsd": text_jsd,
            "text_change": text_jsd + volume,
            "code_jsd": code_jsd,
            "code_change": code_jsd + volume,
        }
        limits = []
        if not n0 or not n1:
            limits.append("The message distribution is undefined for an empty window.")
        if n0 < 20:
            limits.append("The baseline has fewer than 20 log rows.")
        if not n0 and not n1:
            limits.append("There are no logs for this service in either window.")
        if not catalog or service not in catalog.matchers:
            limits.append("No static catalog is available; code buckets use text.")
        selected = sorted(text_counts[0].keys() | text_counts[1].keys(), key=lambda t: (
            -int(bool(ERROR_PATTERN.search(t)) and t not in text_counts[0]),
            -abs(text_counts[1][t] - text_counts[0][t]), t,
        ))[:8]
        messages = [{"evidence_id": evidence_id(service, t), "text": t,
                     "before": text_counts[0][t], "after": text_counts[1][t]} for t in selected]
        services.append({
            "service": service, "rows_before": n0, "rows_after": n1,
            "error_rows_before": errors[0], "error_rows_after": errors[1],
            "new_error_rows_after": new_errors,
            "distribution_defined": bool(n0 and n1),
            "matched_rows_before": matched[0], "matched_rows_after": matched[1],
            "ambiguous_rows_before": ambiguous[0], "ambiguous_rows_after": ambiguous[1],
            "scores": scores, "evidence": messages, "limits": limits,
        })
    return {
        "protocol_version": PROTOCOL_VERSION,
        "window_seconds": window_seconds, "used_rows": used, "excluded_rows": excluded,
        "services": services, "catalog_sha256": catalog.hashes if catalog else {},
        "limits": [
            "Scores rank services for investigation. They are not root-cause probabilities.",
            "The comparison boundary is supplied by the caller, not detected by this tool.",
            "Error counts use keywords. They are not verified failures.",
            "No request correlation or cross-service causal order is established.",
            "Static source and runtime versions have not been verified to match.",
            "A log match is a set of possible code sites, not proof of an executed path.",
            "Missing logs or a missing static match do not prove that a service is healthy.",
        ],
    }


def score_tie_groups(scores: Iterable[float]) -> list[tuple[int, int]]:
    """Partition descending scores into disjoint [start, stop) groups.

    Each group uses its highest score as the fixed anchor. Comparing adjacent
    scores would let several small differences create an overlapping tie.
    """
    values = list(scores)
    if any(not math.isfinite(value) for value in values):
        raise ValueError("Tie groups require finite scores")
    if values != sorted(values, reverse=True):
        raise ValueError("Tie groups require descending scores")
    groups = []
    start = 0
    while start < len(values):
        stop = start + 1
        while stop < len(values) and values[start] - values[stop] <= TIE_ABS_TOLERANCE:
            stop += 1
        groups.append((start, stop))
        start = stop
    return groups


def rank_services(summary: Mapping, method: str = "text_change") -> dict:
    if method not in METHODS:
        raise ValueError(f"Unknown ranking method: {method}")
    ordered = sorted(summary["services"], key=lambda s: (-s["scores"][method], s["service"]))
    maximum = ordered[0]["scores"][method] if ordered else 0.0
    tie_sizes = [0] * len(ordered)
    for start, stop in score_tie_groups(item["scores"][method] for item in ordered):
        tie_sizes[start:stop] = [stop - start] * (stop - start)
    ranked = []
    for index, item in enumerate(ordered):
        score = item["scores"][method]
        ranked.append({
            "service": item["service"], "score": score,
            "tie_size": tie_sizes[index],
            "why": {key: item[key] for key in (
                "rows_before", "rows_after", "error_rows_before", "error_rows_after",
                "new_error_rows_after", "matched_rows_after", "ambiguous_rows_after")},
            "evidence_ids": [e["evidence_id"] for e in item["evidence"][:3]],
            "limits": item["limits"],
            "next_check": "Check the cited messages, affected requests, and downstream dependencies.",
        })
    return {
        "method": method, "status": "ranked_change" if maximum > 0 else "no_signal",
        "max_score": maximum, "ranking": ranked,
        "tie_policy": (
            "Tie groups use descending scores and a fixed tolerance of 1e-12 from each group's maximum. "
            "Display order uses the exact score, then the service name."
        ),
    }


def apply_calibration(ranking: dict, calibration_maxima: Iterable[float], alpha: float = .05) -> dict:
    """Add an empirical tail fraction from separate pre-injection windows.

    This is not a guaranteed p-value: repeated fault families can be dependent.
    No label or evaluated control window is used to set this threshold.
    """
    values = list(calibration_maxima)
    if not 0 < alpha < 1 or any(not math.isfinite(x) or x < 0 for x in values):
        raise ValueError("Calibration requires finite nonnegative scores and 0 < alpha < 1")
    result = dict(ranking)
    fraction = (1 + sum(x >= ranking["max_score"] for x in values)) / (len(values) + 1)
    result["calibration"] = {"n": len(values), "alpha": alpha,
                             "tail_fraction": fraction if values else None,
                             "alarm": bool(values and ranking["max_score"] > 0 and fraction <= alpha),
                             "guarantee": "Empirical comparison only; independence is not established."}
    return result
