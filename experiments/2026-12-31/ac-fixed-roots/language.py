"""Exact finite-word language comparison for serialized builder log FSMs."""
from collections import defaultdict, deque


def literal(edge):
    # Every fixture has a single literal argument. Never use substring/wildcard matching.
    return edge["template"].removesuffix(" <*>")


def event(edge):
    return (edge["method_node_id"], edge["log_call_node_id"], edge["template"])


class Machine:
    def __init__(self, fsm, symbol=event):
        self.start = frozenset(fsm["start_states"])
        self.end = set(fsm["terminal_states"])
        self.next = defaultdict(lambda: defaultdict(set))
        states = {s["id"] for s in fsm["states"]}
        assert self.start <= states and self.end <= states
        for e in fsm["transitions"]:
            u, v = e["source_segment_id"], e["target_segment_id"]
            assert u in states and v in states
            self.next[u][symbol(e)].add(v)

    def step(self, states, label):
        return frozenset(q for p in states for q in self.next[p].get(label, ()))

    def labels(self, states):
        return {label for p in states for label in self.next[p]}

    def accepts(self, word):
        states = self.start
        for s in word:
            states = self.step(states, s)
        return bool(states & self.end)


def compare(a, b):
    """Explore reachable pairs of state subsets. Return a shortest distinguishing word."""
    queue = deque([(a.start, b.start, [])])
    seen = {(a.start, b.start)}
    while queue:
        u, v, word = queue.popleft()
        if bool(u & a.end) != bool(v & b.end) or bool(u) != bool(v):
            return dict(equal=False, witness=word, left_accepts=bool(u & a.end),
                        right_accepts=bool(v & b.end), left_prefix=bool(u),
                        right_prefix=bool(v), pairs=len(seen))
        for label in sorted(a.labels(u) | b.labels(v)):
            pair = (a.step(u, label), b.step(v, label))
            if pair not in seen:
                seen.add(pair)
                queue.append((*pair, word + [label]))
    return dict(equal=True, pairs=len(seen))


def catalog(left, right):
    names = sorted(set(left) & set(right))
    details = {}
    for label, proj in [("physical", event), ("text", literal)]:
        details[label] = {n: compare(Machine(left[n], proj), Machine(right[n], proj))
                          for n in names}
    return dict(missing=sorted(left.keys() - right.keys()), added=sorted(right.keys() - left.keys()),
                equal=left.keys() == right.keys() and all(
                    d["equal"] for values in details.values() for d in values.values()), **details)
