"""New simulations. Route, report, extraction and null labels have separate RNG streams."""
from dataclasses import dataclass
from random import Random

from ranking import Edge, Observation

SEED = 20261231
N = 1024
WIDTH = 8
BUNDLES = 12
SIZE = WIDTH * BUNDLES
ROOT = -1
SIGNALS = ("type", "direction", "fanout", "fanin", "uncertainty")
WORLDS = ("mixed", "wrong_edges", "null_graph", "disconnected", "flat", "positive",
          *SIGNALS, "hub_cause", "wrong_confidence", "null_label")


def rng(i, stream):
    return Random(f"W1/{SEED}/{i}/{stream}")


@dataclass(frozen=True)
class Case:
    groups: tuple[tuple[int, ...], ...]
    route: int
    candidates: tuple[tuple[int, int, int], ...]
    hint: int


def case(i):
    route_rng = rng(i, "execution")
    perm = route_rng.sample(range(SIZE), SIZE)
    groups = tuple(tuple(perm[j:j+WIDTH]) for j in range(0, SIZE, WIDTH))
    route = route_rng.randrange(BUNDLES)
    # Runtime selects a method before any graph observation is made.
    target = route_rng.choice(groups[route])
    r = rng(i, "report")
    classes = r.sample([j // WIDTH for j in range(SIZE)], SIZE)
    tokens = [sum(r.random() < (0.37 if j == target else 0.22) for _ in range(12))
              for j in range(SIZE)]
    hint = classes[target] if r.random() < 1 / 3 else r.choice(
        [x for x in range(BUNDLES) if x != classes[target]])
    candidates = tuple((j, tokens[j], classes[j]) for j in range(SIZE))
    return Case(groups, route, candidates, hint), target, rng(i, "null").randrange(SIZE)


def dependency(u, v, flow, alternatives=1):
    return Edge(v, u, "FLOW", alternatives) if flow else Edge(u, v, "CALL", alternatives)


def observe(i, c, world):
    """Graph extractor knows the latent route, never which of its methods failed."""
    if world not in WORLDS:
        raise ValueError(world)
    mixed = world in ("mixed", "wrong_edges", "null_graph", "disconnected", "null_label")
    active = rng(i, "independent").randrange(BUNDLES) if world == "null_graph" else c.route
    r = rng(i, "measurements")
    extra = rng(i, "competitors")
    orientation = rng(i, "relations")
    edges = []
    hubs = []
    for j, group in enumerate(c.groups):
        gate = -2 - j
        # The five observed properties are conditionally independent given route.
        on = j == active
        prop = {}
        for name in SIGNALS:
            if mixed:
                prop[name] = r.random() < (0.80 if on else 0.50)
            elif world in (name, "positive"):
                prop[name] = on
            elif (name, world) in (("fanin", "hub_cause"), ("uncertainty", "wrong_confidence")):
                prop[name] = not on
            else:
                prop[name] = True
        u, v = (ROOT, gate) if prop["direction"] else (gate, ROOT)
        alternatives = 1 if prop["uncertainty"] else 4
        flow = orientation.choice((False, True))
        edges.append(dependency(u, v, flow, alternatives) if prop["type"]
                     else Edge(u, v, "REF", alternatives))
        for node in group:
            edges.append(dependency(gate, node, orientation.choice((False, True))))
            if not prop["fanin"]:
                hubs.append(node)
                # Independent context callers outside the fixed ranking universe.
                edges.extend(Edge(-1000 - node*7 - k, node, "CALL") for k in range(7))
        if not prop["fanout"]:
            edges.extend(Edge(gate, -2000 - j*24 - k, "CALL") for k in range(24))
        if mixed:
            other = [x for x in range(SIZE) if x not in group]
            for node in extra.sample(other, 2):
                edges.append(dependency(gate, node, extra.choice((False, True)), 4))

    if mixed:
        # Keep endpoints fixed. The wrong-edge world misclassifies hints as exact calls.
        shortcuts = extra.sample(hubs, min(12, len(hubs)))
        kind = "CALL" if world == "wrong_edges" else "REF"
        edges.extend(Edge(ROOT, x, kind) for x in shortcuts)
    if world == "disconnected":
        edges = [e for e in edges if ROOT not in (e.tail, e.head)]
    rng(i, "shuffle").shuffle(edges)
    return Observation(ROOT, c.candidates, c.hint, tuple(edges))
