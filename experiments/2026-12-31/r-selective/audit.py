"""Post-run cross-check. Rebuild lists and primary paired intervals independently.

Uses the frozen synthetic draw function but neither predict() nor evaluation.py.
The audit reads the hidden target only to score its reconstructed lists.
"""

import json
import math
import random
from collections import Counter

from simulation import CFG, ROOT, families, family_rates, simulate


def check(condition, message):
    if not condition:
        raise ValueError(message)


def recount(split, world):
    clusters = []
    calls = Counter()
    for family in families(split):
        rates = family_rates(family, world)
        cluster = Counter()
        for project in range(CFG["projects_per_family"]):
            for i in range(CFG["queries_per_project"]):
                skip, obs, label = simulate((family, project, i), rates, CFG["worlds"][world]["calibration"])
                calls["submitted"] += 1
                calls[skip or "eligible"] += 1
                if skip:
                    continue
                # Check the locked R1 rule literally, without importing expand.
                tied = obs.scores.count(max(obs.scores)) > 1
                choose = (obs.index_ready and obs.anchor_matches == 1
                          and obs.confidence >= 0.8 and (tied or obs.unresolved))
                available = bool(obs.neighbors)
                check(available == (obs.index_ready and obs.anchor_matches > 0), "Availability")
                ordered = sorted(range(40), key=lambda x: (-obs.scores[x], obs.tie_order.index(x)))
                text = set(ordered[:10])
                graph = set(obs.neighbors)
                for method in ordered:
                    if len(graph) < 10:
                        graph.add(method)
                pick = graph if choose else text
                t, g, s = (label.cause in candidates for candidates in (text, graph, pick))
                cluster.update(n=1, t=t, g=g, s=s, available=available, chosen=choose,
                               better_text=s > t, worse_text=s < t, better_graph=s > g,
                               worse_graph=s < g, both=g and t, graph_only=g > t, text_only=t > g,
                               missed=choose and not s, incumbent=choose and t)
        clusters.append(cluster)
    return clusters, calls


def verify(split, world, data):
    clusters, calls = recount(split, world)
    check(calls == data["eligible_flow"], "Coverage flow")
    total = sum(clusters, Counter())
    for arm, field in (("text", "t"), ("graph", "g"), ("selective", "s")):
        check(data["policies"][arm]["hits"] == total[field], arm)
    for pair, fields in [
        (data["policies"]["selective"]["vs_text"], ("better_text", "worse_text")),
        (data["policies"]["graph"]["vs_text"], ("graph_only", "text_only")),
        (data["selective_vs_graph"], ("better_graph", "worse_graph"))
    ]:
        check((pair["gains"], pair["losses"]) == tuple(total[f] for f in fields), "Pairs")
    check(total["chosen"] == data["policies"]["selective"]["calls"], "Call budget")
    check(total["available"] == data["policies"]["graph"]["calls"], "Availability budget")
    check(total["missed"] == total["n"] - total["s"]
          - data["policies"]["selective"]["fallback_misses"], "Selective risk")

    # Count sampled multiplicities instead of concatenating sampled records.
    spec = CFG["bootstrap"]
    rng = random.Random(spec["seed"])
    size = len(clusters)
    cost = CFG["graph_cost"]
    values = {"text": [], "graph": []}
    vectors = [(row["n"], row["t"], row["g"] - cost * row["available"],
                row["s"] - cost * row["chosen"]) for row in clusters]
    for _ in range(spec["replicates"]):
        counts = Counter(int(rng.random() * size) for _ in range(size))
        n = text = graph = selective = 0
        for index, m in counts.items():
            n_i, t_i, g_i, s_i = vectors[index]
            n += n_i * m
            text += t_i * m
            graph += g_i * m
            selective += s_i * m
        values["text"].append((selective - text) / n)
        values["graph"].append((selective - graph) / n)
    for arm, draws in values.items():
        reported = data["intervals"]["utility_vs_" + arm]
        check(reported["valid"] == len(draws), "Dropped bootstrap draw")
        draws.sort()
        for key, quantile in [("lo", "lower"), ("hi", "upper")]:
            value = draws[math.ceil(spec[quantile] * len(draws)) - 1]
            check(abs(reported[key] - value) < 5.1e-9, f"{world} {arm} {key}")
    print(split, world, total["n"], "paired counts and utility intervals agree")


if __name__ == "__main__":
    for fold in ("train", "dev", "test"):
        saved = json.loads((ROOT / "results" / f"{fold}.json").read_text())
        expected = set(CFG["worlds"]) if fold == "test" else {"reference"}
        check(set(saved["worlds"]) == expected, "Missing or extra world")
        for name, result in saved["worlds"].items():
            verify(fold, name, result)
