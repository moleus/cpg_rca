"""Two-hop synthetic RCA rankers. Nothing in this module accepts gold or a scenario."""
from dataclasses import dataclass
from collections import defaultdict, Counter


@dataclass(frozen=True, slots=True)
class Edge:
    tail: int
    head: int
    kind: str
    alternatives: int = 1

    def __post_init__(self):
        if self.kind not in ("CALL", "FLOW", "REF") or self.alternatives < 1:
            raise ValueError(self)


@dataclass(frozen=True, slots=True)
class Observation:
    anchor: int
    # (opaque id, number of matching tokens, class)
    candidates: tuple[tuple[int, int, int], ...]
    class_hint: int
    edges: tuple[Edge, ...]


ARMS = ("text", "distance", "class", "specific", "no_type", "no_direction",
        "no_fanout", "no_fanin", "no_uncertainty")


@dataclass(frozen=True, slots=True)
class Path:
    denominator: int
    # Each step records (from, to, traversed relation, fanout, alternatives)
    steps: tuple[tuple[int, int, str, int, int], ...]
    fanin: int


@dataclass(slots=True)
class Prediction:
    order: list[int]
    best: dict[int, Path]
    scans: int
    expansions: int


def adjacency(edges, arm):
    """Distinguish stored direction from allowed traversal. Collapse parallel arcs."""
    adj = defaultdict(dict)
    incoming = Counter()

    def add(u, v, relation, alternatives):
        if u == v:
            return
        if v not in adj[u]:
            incoming[v] += 1
        else:
            alternatives, relation = min((alternatives, relation), adj[u][v])
        adj[u][v] = alternatives, relation

    for e in edges:
        if e.kind == "REF" and arm not in ("distance", "no_type"):
            continue
        u, v = e.tail, e.head
        if e.kind == "FLOW":
            u, v = v, u
        direct = ("-" if e.kind == "FLOW" else "+") + e.kind
        m = 1 if arm in ("distance", "no_uncertainty") else e.alternatives
        add(u, v, direct, m)
        if arm in ("distance", "no_direction"):
            add(v, u, ("+" if direct[0] == "-" else "-") + e.kind, m)
    return adj, incoming


def paths(obs, arm, candidates):
    adj, incoming = adjacency(obs.edges, arm)
    best = {}
    expansions = 0

    def visit(u, previous, product):
        nonlocal expansions
        neighbours = adj.get(u, {})
        fanout = 1 if arm in ("distance", "no_fanout") else len(neighbours)
        for v, (mult, relation) in neighbours.items():
            expansions += 1
            if v == obs.anchor:
                continue
            steps = previous + ((u, v, relation, fanout, mult),)
            prefix = product * fanout * mult
            if v in candidates:
                fanin = 1 if arm in ("distance", "no_fanin") else incoming[v]
                den = len(steps) if arm == "distance" else prefix * fanin
                if v not in best or (den, steps) < (best[v].denominator, best[v].steps):
                    best[v] = Path(den, steps, fanin)
            if len(steps) == 1:
                visit(v, steps, prefix)

    visit(obs.anchor, (), 1)
    return best, expansions


def rank(obs: Observation, arm: str) -> Prediction:
    if arm not in ARMS:
        raise ValueError(arm)
    ids = {x[0] for x in obs.candidates}
    if len(ids) != len(obs.candidates) or obs.anchor in ids:
        raise ValueError("the candidate pool must be unique and exclude the anchor")
    scans = expansions = 0
    best = {}
    if arm not in ("text", "class"):
        scans = len(obs.edges)
        best, expansions = paths(obs, arm, ids)

    def key(row):
        node, text, cls = row
        if arm == "text":
            first = 0
        elif arm == "class":
            first = int(cls != obs.class_hint)
        else:
            first = best[node].denominator if node in best else float("inf")
        return first, -text, node

    return Prediction([r[0] for r in sorted(obs.candidates, key=key)],
                      best, scans, expansions)
