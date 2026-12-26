"""Walk back from the observed lines: which methods could have influenced them, and how far they are."""

from functools import cached_property
from heapq import heapify, heappop, heappush
from typing import NamedTuple

from .dependence import FIELD, START, method_of, spread

LIMIT = 40.0                # farther methods are not looked for
TO_FORGOTTEN = 2.5
FORGOTTEN_LIMIT = 25
INFINITY = float("inf")


class Start(NamedTuple):
    """An observed place. line is 0 when only the method is known."""
    method: int
    line: int
    cost: float = 0.0
    is_whole: bool = True   # False for a caller in a stack trace: only the conditions of the line matter
    is_log: bool = False    # the line writes a log message, so the code after it ran as well


class Walk:
    """The shortest ways from the starts. cost: {method: cost}, 0 is the observed place. With `only` the walk stays inside these methods."""

    def __init__(self, dependences, starts, only=None):
        self.dependences, self.graph, self.starts = dependences, dependences.graph, starts
        self.cost = {}
        self._best = []             # number of a node -> cost
        self._origin = []           # number of a node -> the node before it on the way from the start
        self._run(self._first_nodes(), None if only is None else {*only, -1})

    def _first_nodes(self):
        """[(cost, node)]"""
        project, number_of, out = self.graph.project, self.dependences.number_of, []
        for s in self.starts:
            out.append((s.cost, number_of[START, s.method, s.line, s.is_whole]))
            if not s.line:          # it may be another method with this name
                same = project.own_methods[project.method_type[s.method]][project.methods[s.method].name]
                out += [(s.cost + 1, number_of[START, m, 0, s.is_whole]) for m in same if m != s.method and not project.methods[m].is_initializer]
        return out

    def _run(self, first, only):
        best, origin, cost, edges, nodes = self._best, self._origin, self.cost, self.dependences.edges, self.dependences.nodes
        heap = [(c, n) for c, n in first]
        heapify(heap)
        best += [INFINITY] * len(nodes)
        origin += [None] * len(nodes)
        for c, n in first:
            best[n] = min(c, best[n])
        while heap:
            at, node = heappop(heap)
            if at > LIMIT:
                break
            if at > best[node]:
                continue
            next_nodes, methods = edges(node)
            if len(nodes) > len(best):
                origin += [None] * (len(nodes) - len(best))
                best += [INFINITY] * (len(nodes) - len(best))
            for step, ms in methods:
                c = at + step
                for m in ms if c <= LIMIT else ():
                    if c < cost.get(m, INFINITY) and (only is None or m in only):
                        cost[m] = c
            for step, ns in next_nodes:
                c = at + step
                for n in ns if c <= LIMIT else ():
                    if c < best[n] and (only is None or method_of(nodes[n]) in only):
                        best[n], origin[n] = c, node
                        heappush(heap, (c, n))

    def reached(self):
        """(node, cost)"""
        return ((node, c) for node, c in zip(self.dependences.nodes, self._best) if c < INFINITY)

    @cached_property
    def forgotten(self):
        """The only trace of code that nobody wrote: methods that could have changed a field on the way but do not, and methods that ran before the
        observed line and did not fail. After a log line also the calls that follow it: "deleting old files" comes before the deletion. {method: cost}"""
        out = self._called_near_starts()
        nearest = {}                # class -> cost of its nearest field on the way
        for node, c in self.reached():
            if node[0] == FIELD:
                nearest[node[1].owner] = min(c, nearest.get(node[1].owner, INFINITY))
        for t, c in nearest.items():
            methods = self.graph.project.methods_of(t)
            for m in methods:
                out[m] = min(out.get(m, INFINITY), c + TO_FORGOTTEN + spread(1 + len(methods), 0.25))
        return {m: c for m, c in out.items() if c <= LIMIT and c < self.cost.get(m, INFINITY)}

    def _called_near_starts(self):
        values, graph, out, front, seen, nearest = self.graph.project.values, self.graph, {}, [], set(), {}
        for s in self.starts:
            for i, call in values[s.method].calls.items():
                if not s.line or call.line <= s.line or s.is_log:
                    front += [(s.cost + TO_FORGOTTEN, t) for t in graph.targets.of(s.method, i)]
        heapify(front)
        while front:
            c, m = heappop(front)
            if c < out.get(m, INFINITY) and c < FORGOTTEN_LIMIT:
                out[m] = c
                for i in values[m].calls:
                    group = graph.target_group.get((m, i))
                    if group in seen:               # an earlier call with the same targets is not farther
                        continue
                    if group is not None:
                        seen.add(group)
                    targets = graph.targets.of(m, i)
                    step = c + 1 + spread(len(targets))
                    for t in targets if step < FORGOTTEN_LIMIT else ():
                        if step < nearest.get(t, INFINITY):
                            nearest[t] = step
                            heappush(front, (step, t))
        return out

    @cached_property
    def _nearest(self):
        """method -> (cost, number) of its nearest node"""
        out = {}
        for n, (node, c) in enumerate(zip(self.dependences.nodes, self._best)):
            if c < out.get(method_of(node), (INFINITY,))[0]:
                out[method_of(node)] = c, n
        return out

    def path(self, methods):
        """Nodes from the start to the nearest node of one of the methods, [] when the walk did not reach them."""
        out, ends = [], [self._nearest[m] for m in methods if m in self._nearest]
        n = min(ends)[1] if ends else None
        while n is not None:
            out.append(self.dependences.nodes[n])
            n = self._origin[n]
        return out[::-1]
