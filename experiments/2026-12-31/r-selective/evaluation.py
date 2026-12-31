"""Family-paired estimates. Only this stage joins decisions to synthetic truth."""

import math
import random
from collections import Counter, defaultdict
from typing import NamedTuple

from simulation import CFG, CUTS, families, freeze

COST = CFG["graph_cost"]


def ratio(num, den):
    return num / den if den else None


class Totals(NamedTuple):
    n: int
    text_hits: int
    available: int
    graph_gains: int
    graph_losses: int
    available_text_hits: int
    selected: int
    gains: int
    losses: int
    selected_text_hits: int
    random_net: float


def family_total(rows, cut_index):
    """rows contain (text hit, graph hit, available, gate decisions)."""
    text_hits = available = ag = al = at = calls = gains = losses = incumbent = 0
    for hit, graph_hit, ready, use in rows:
        win, loss = graph_hit and not hit, hit and not graph_hit
        if not ready and (win or loss or any(use)):
            raise ValueError("Unavailable graph changed the output")
        text_hits += hit
        available += ready
        at += ready and hit
        ag += win
        al += loss
        if use[cut_index]:
            calls += 1
            gains += win
            losses += loss
            incumbent += hit
    random_net = (ag - al) * calls / available if available else 0.0
    return Totals(len(rows), text_hits, available, ag, al, at, calls,
                  gains, losses, incumbent, random_net)


def pool(records):
    return Totals(*map(sum, zip(*records)))


def policy(t, calls, wins, losses, incumbent):
    on_route = incumbent + wins - losses
    hits = t.text_hits + wins - losses
    return {
        "calls": calls,
        "hits": hits,
        "vs_text": {"gains": wins, "losses": losses},
        "expanded_text_hits": incumbent,
        "expanded_hits": on_route,
        "fallback_misses": t.n - calls - (t.text_hits - incumbent),
        "coverage": ratio(calls, t.n),
        "available_coverage": ratio(calls, t.available),
        "hit_rate": ratio(hits, t.n),
        "utility": ratio(hits - COST * calls, t.n),
        "miss_risk_on_calls": ratio(calls - on_route, calls),
        "text_miss_risk_on_calls": ratio(calls - incumbent, calls),
        "harm_on_calls": ratio(losses, calls),
        "harm_on_incumbents": ratio(losses, incumbent),
        "net_utility_per_call_vs_text": ratio(wins - losses - COST * calls, calls)
    }


def policies(t):
    return {
        "text": policy(t, 0, 0, 0, 0),
        "graph": policy(t, t.available, t.graph_gains, t.graph_losses, t.available_text_hits),
        "selective": policy(t, t.selected, t.gains, t.losses, t.selected_text_hits)
    }


def contrasts(t):
    s, g = t.gains - t.losses, t.graph_gains - t.graph_losses
    return {
        "coverage": ratio(t.selected, t.n),
        "miss_risk_on_calls": ratio(t.selected - t.selected_text_hits - s, t.selected),
        "harm_on_calls": ratio(t.losses, t.selected),
        "harm_on_incumbents": ratio(t.losses, t.selected_text_hits),
        "net_utility_per_call_vs_text": ratio(s - COST * t.selected, t.selected),
        "hit_rate_vs_text": ratio(s, t.n),
        "hit_rate_vs_graph": ratio(s - g, t.n),
        "utility_vs_text": ratio(s - COST * t.selected, t.n),
        "utility_vs_graph": ratio(s - g + COST * (t.available - t.selected), t.n),
        "utility_vs_matched_random": ratio(s - t.random_net, t.n),
        "graph_utility_vs_text": ratio(g - COST * t.available, t.n)
    }


def percentile(values, p):
    if not values:
        return None
    return sorted(values)[math.ceil(p * len(values)) - 1]


def bootstrap(records):
    spec = CFG["bootstrap"]
    rng = random.Random(spec["seed"])
    samples = {name: [] for name in contrasts(pool(records))}
    for _ in range(spec["replicates"]):
        draw = rng.choices(records, k=len(records))
        for name, value in contrasts(pool(draw)).items():
            if value is not None:
                samples[name].append(value)
    return {name: {"valid": len(vals), "lo": percentile(vals, spec["lower"]),
                   "hi": percentile(vals, spec["upper"])}
            for name, vals in samples.items()}


def gate_state(e):
    if not e.index_ready:
        return "index_unavailable"
    if not e.anchor_matches:
        return "missing_anchor"
    if e.anchor_matches != 1:
        return "ambiguous_anchor"
    if e.relationship_confidence < CFG["threshold"]:
        return "low_confidence"
    if not (e.unresolved_symbol or e.text_top_tie):
        return "no_weak_text_signal"
    return "expanded"


def describe(blind, labels):
    if blind.keys() != labels.keys():
        raise ValueError("Predictions and labels must match exactly")
    rows = defaultdict(list)
    reasons, bins, weak = Counter(), defaultdict(Counter), defaultdict(Counter)
    for key, (decision, observed) in blind.items():
        truth = labels[key]
        e = decision.evidence
        state = gate_state(e)
        if decision.use[0] != (state == "expanded"):
            raise ValueError("Decision accounting differs from frozen rule")
        reasons[state] += 1
        hit = truth.cause in decision.text
        graph_hit = truth.cause in decision.graph
        rows[key[0]].append((hit, graph_hit, e.available(), decision.use))
        signal = "weak" if e.unresolved_symbol or e.text_top_tie else "other"
        weak[signal].update(n=1, text_hits=hit)
        if e.available() and e.anchor_matches == 1:
            exact = set(observed) == set(truth.true_callees)
            for name in [str(e.relationship_confidence)] + (["selected"] if decision.use[0] else []):
                bins[name].update(n=1, exact=exact, reported=e.relationship_confidence,
                                  contains_cause=truth.cause in observed)
    calibration = {key: {"n": b["n"], "mean_q": b["reported"] / b["n"],
                         "exact_fraction": b["exact"] / b["n"],
                         "cause_in_set": b["contains_cause"] / b["n"]}
                   for key, b in bins.items()}
    return rows, {"gate_counts": dict(reasons), "text_signal": dict(weak),
                  "unique_anchor_calibration": calibration}


def evaluate(split, world):
    counts, digests, blind, labels = freeze(split, world)
    rows, diagnostics = describe(blind, labels)
    records = [family_total(rows[f], 0) for f in families(split)]
    t = pool(records)
    if t.n != counts["eligible"] or t.n == 0:
        raise ValueError("Invalid eligible denominator")
    sensitivity = {}
    for i, cut in enumerate(CUTS[1:], 1):
        alt = pool([family_total(rows[f], i) for f in families(split)])
        sensitivity[str(cut)] = policies(alt)["selective"]
    return {
        "families": len(records), "eligible_flow": counts, "sha256": digests,
        "diagnostics": diagnostics, "policies": policies(t),
        "selective_vs_graph": {"gains": t.graph_losses - t.losses,
                               "losses": t.graph_gains - t.gains},
        "matched_random": {"expected_hits": t.text_hits + t.random_net,
                           "utility": (t.text_hits + t.random_net - COST * t.selected) / t.n},
        "contrasts": contrasts(t), "intervals": bootstrap(records),
        "sensitivity": sensitivity
    }


def verdict(results):
    checks = {}
    for world in ("reference", "shift"):
        for comparator in ("text", "graph"):
            lower = results[world]["intervals"]["utility_vs_" + comparator]["lo"]
            checks[f"{world}_lower_vs_{comparator}_positive"] = lower is not None and lower > 0
    for world in ("stale", "null"):
        checks[f"{world}_mean_vs_text_nonnegative"] = results[world]["contrasts"]["utility_vs_text"] >= 0
    checks["positive_mean_vs_text_positive"] = results["positive"]["contrasts"]["utility_vs_text"] > 0
    return {"conditions": checks, "passes_all": all(checks.values())}
