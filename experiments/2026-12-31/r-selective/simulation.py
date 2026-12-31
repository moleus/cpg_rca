"""Generate synthetic snapshots, then freeze paired actions before evaluation."""

import hashlib
import json
import random
from collections import Counter
from dataclasses import astuple
from pathlib import Path
from typing import NamedTuple

from gate import Evidence, expand

ROOT = Path(__file__).resolve().parent
CFG = json.loads((ROOT / "protocol.json").read_text())
CUTS = (CFG["threshold"], *CFG["sensitivity_only"])


class Observation(NamedTuple):
    scores: tuple[int, ...]
    tie_order: tuple[int, ...]
    index_ready: bool
    anchor_matches: int
    confidence: float
    unresolved: bool
    neighbors: tuple[int, ...]


class Truth(NamedTuple):
    cause: int
    true_callees: tuple[int, ...]


class Decision(NamedTuple):
    evidence: Evidence
    text: tuple[int, ...]
    graph: tuple[int, ...]
    use: tuple[bool, ...]


def families(split):
    return range(*CFG["splits_half_open"][split])


def family_rates(family, world):
    rng = random.Random(f"family/{CFG['seed']}/{family}")
    w = CFG["worlds"][world]
    route_offset = rng.uniform(-0.10, 0.10)
    return (w["route"] + (0 if world == "null" else route_offset),
            w["opaque"] + rng.uniform(-0.12, 0.12),
            w["noise"] + rng.uniform(-0.04, 0.04),
            w["unique"] + rng.uniform(-0.10, 0.10))


def exclusion(has_report, has_snapshot):
    if not has_report:
        return "missing_report"
    if not has_snapshot:
        return "missing_snapshot"
    return None


def simulate(key, rates, calibration):
    """IDs 0..39 are local to the (family, project, report) key.

    No random call count depends on route, lexical overlap, extraction quality
    or caller identity, so counterfactual worlds share the same random draws.
    """
    rng = random.Random(f"query/{CFG['seed']}/" + "/".join(map(str, key)))
    skip = exclusion(rng.random() >= CFG["p_no_report"],
                     rng.random() >= CFG["p_no_snapshot"])
    if skip:
        return skip, None, None

    route, opacity, noise, unique = rates
    n, width = CFG["methods"], CFG["fanout"]
    ids = range(n)
    topology = rng.sample(ids, n)
    callees = tuple(topology[:width])
    decoy = tuple(topology[width:2 * width])
    unrelated = tuple(rng.sample(ids, width))
    # Draw both choices before branching to keep random streams aligned.
    inside = rng.choice(callees)
    outside = rng.choice(topology[width:])
    cause = inside if rng.random() < route else outside
    signal = "opaque" if rng.random() < opacity else "clear"
    unresolved = rng.random() < CFG["p_unresolved_symbol"][signal]
    scores = []
    for node in ids:
        prob = CFG["target_token_p"][signal] if node == cause else noise
        scores.append(sum(rng.random() < prob for _ in range(CFG["tokens"])))
    tie_order = tuple(rng.sample(ids, n))
    ready = rng.random() >= CFG["p_no_index"]
    match = rng.random()
    anchors = 0 if match < 0.12 else (1 if match < 0.12 + unique else 3)
    first_of_three_correct = rng.random() < 1 / 3
    q = rng.choice(CFG["confidence_levels"])
    prob = {"nominal": q, "inverted_squared": (1 - q) ** 2}[calibration]
    extracted = callees if rng.random() < prob else decoy
    if not ready or anchors == 0:
        neighbors = ()
    elif anchors == 3 and not first_of_three_correct:
        neighbors = unrelated
    else:
        neighbors = extracted
    obs = Observation(tuple(scores), tie_order, ready, anchors, q, unresolved, neighbors)
    return None, obs, Truth(cause, callees)


def predict(obs: Observation) -> Decision:
    """The prediction API has no label, split, family, world or seed argument."""
    order = sorted(obs.tie_order, key=obs.scores.__getitem__, reverse=True)
    evidence = Evidence(obs.index_ready, obs.anchor_matches, obs.confidence,
                        obs.unresolved, obs.scores[order[0]] == obs.scores[order[1]])
    use = tuple(expand(evidence, cut) for cut in CUTS)
    text = tuple(order[:CFG["k"]])
    # Compute the always-graph counterfactual once, even on selective abstentions.
    if evidence.available():
        adjacent = set(obs.neighbors)
        if len(adjacent) != CFG["fanout"] or not adjacent.issubset(order):
            raise ValueError("Invalid observed neighborhood")
        graph = tuple(sorted(order, key=lambda x: x not in adjacent)[:CFG["k"]])
    else:
        graph = text
    return Decision(evidence, text, graph, use)


def feed(digest, row):
    digest.update((json.dumps(row, separators=(",", ":")) + "\n").encode())


def freeze(split, world):
    """Commit to all pre-score lists and decisions before joining any labels."""
    counts = Counter(submitted=0, missing_report=0, missing_snapshot=0, eligible=0)
    hashes = {k: hashlib.sha256() for k in ("gate_inputs_and_text", "actions", "labels")}
    blind, labels = {}, {}
    for family in families(split):
        rates = family_rates(family, world)
        for project in range(CFG["projects_per_family"]):
            for query in range(CFG["queries_per_project"]):
                key = family, project, query
                reason, obs, truth = simulate(key, rates, CFG["worlds"][world]["calibration"])
                counts["submitted"] += 1
                counts[reason or "eligible"] += 1
                if reason:
                    continue
                decision = predict(obs)
                blind[key] = (decision, obs.neighbors)
                labels[key] = truth
                feed(hashes["gate_inputs_and_text"], (key, astuple(decision.evidence), decision.text))
                feed(hashes["actions"], (key, decision.text, decision.graph, decision.use))
    for key in labels:
        feed(hashes["labels"], (key, labels[key]))
    return dict(counts), {k: h.hexdigest() for k, h in hashes.items()}, blind, labels
