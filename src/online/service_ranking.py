"""Rank service-level incident candidates from two equal raw log windows."""
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import groupby
import math
import re

import pandas as pd

from src.online.rpc_evidence import graph_index, match_sites

ERROR = re.compile(r"\b(error|errors|failed|failure|exception|timeout|fatal|panic|unavailable)\b", re.I)
FRAME = re.compile(r'^\s+(?:at\s+[\w.$<>:/+]+\s*\(|File "[^"]+",\s+line \d+)', re.M)


def fuse(channels):
    votes = defaultdict(list)
    for scores in channels:
        ordered = sorted(((s, v) for s, v in scores.items() if v > 0),
                         key=lambda item: (-item[1], item[0]))
        for score, tied in groupby(enumerate(ordered, 1), key=lambda row: row[1][1]):
            entries = list(tied)
            term = 1 / (60 + entries[0][0])
            for _, (service, _) in entries:
                votes[service].append(term)
    return {service: math.fsum(terms) for service, terms in votes.items()}


def rank_services(chunks, center, seconds, artifacts, limit=3, cpg_root=None):
    """Consume canonical timestamp/service/message chunks. Return complete tie groups."""
    index, graph = graph_index(artifacts, cpg_root)
    delta = pd.Timedelta(seconds=seconds)
    start, end = center - delta, center + delta
    totals = defaultdict(lambda: [Counter(), Counter()])
    matched = defaultdict(lambda: [0.0, 0.0])
    proofs = {}

    @lru_cache(maxsize=2048)
    def sites(service, message):
        return match_sites(index, service, message)

    for chunk in chunks:
        window = chunk.loc[(chunk["timestamp"] >= start) & (chunk["timestamp"] < end)
                           & chunk["service"].ne(""), ["timestamp", "service", "message"]]
        counts = window.groupby([window["timestamp"] >= center, "service", "message"], sort=False).size()
        for (after, service, message), count in counts.items():
            n = int(count)
            side = int(after)
            row = totals[service][side]
            row["events"] += n
            stack = bool(FRAME.search(message))
            if stack:
                row["stacks"] += n
            if not (stack or ERROR.search(message)):
                continue
            row["errors"] += n
            found = sites(service, message)
            for routes in found:
                key = service, routes[0]["call_id"]
                matched[key][side] += n / len(found)
                proofs[key] = routes

    signals = {name: {} for name in ("error_change", "stack_change", "volume_change", "scoped_rpc")}
    for service, (pre, post) in totals.items():
        a, b = pre["events"], post["events"]
        change = post["errors"] / max(1, b) - pre["errors"] / max(1, a)
        signals["error_change"][service] = max(0, post["errors"] - pre["errors"]) * max(0, change)
        signals["stack_change"][service] = max(0, post["stacks"] - pre["stacks"])
        signals["volume_change"][service] = abs(b - a) / math.sqrt(max(1, a + b))

    rpc_votes = Counter()
    witnesses = defaultdict(list)
    for key, (pre, post) in sorted(matched.items()):
        if post <= pre:
            continue
        targets = defaultdict(list)
        for proof in proofs[key]:
            targets[proof["target"]].append(proof)
        for target, routes in targets.items():
            hops = min(r["method_hops"] for r in routes)
            rpc_votes[target] += (post - pre) / (len(targets) * (1 + hops))
            witnesses[target].extend(dict(r, before=pre, after=post) for r in routes)
    signals["scoped_rpc"] = rpc_votes
    scores = fuse(signals.values())
    candidates = []
    tied_at_budget = False
    ordered = sorted(scores, key=lambda service: (-scores[service], service))
    for score, tied in groupby(ordered, key=scores.get):
        group = list(tied)
        if len(candidates) + len(group) > limit:
            tied_at_budget = len(candidates) < limit
            break
        for service in group:
            pre, post = totals[service]
            candidates.append({"service": service, "score": score,
                "signals": [name for name, channel in signals.items() if channel.get(service, 0) > 0],
                "observed_counts": {k: [pre[k], post[k]] for k in ("events", "errors", "stacks")},
                "rpc_witnesses": witnesses[service][:2], "rpc_witness_count": len(witnesses[service])})
    return {"candidates": candidates, "tied_at_budget": tied_at_budget,
            "score_semantics": "inspection priority", "scored_services": len(scores),
            "graph": graph, "windows": {"start": start.isoformat(), "boundary": center.isoformat(),
                "end": end.isoformat(), "before_events": sum(v[0]["events"] for v in totals.values()),
                "after_events": sum(v[1]["events"] for v in totals.values())}}
