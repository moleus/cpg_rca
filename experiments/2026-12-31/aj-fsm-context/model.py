"""Finite languages of tiny synchronous programs. No dependency on the extractor."""

from collections import defaultdict, deque
from dataclasses import dataclass
from itertools import product

LIMIT = 7
DEPTH = 8  # number of active calls, root excluded
BUDGET = 100_000
Program = dict[str, tuple[str, ...]]  # uppercase = physical log, lowercase = call


@dataclass(frozen=True)
class Case:
    name: str
    group: str
    program: Program
    limit: int = LIMIT


def cases():
    # Factorial grid. Every alternative ends in its own normal return.
    for shape, tail, wrappers, variant in product(
        ("one", "adjacent", "separated", "fork"), (0, 1), range(3), ("log", "branch", "early")
    ):
        last = "D" if tail else ""
        root = {
            "one": ("f" + last,),
            "adjacent": ("ff" + last,),
            "separated": ("AfBf" + last,),
            "fork": ("AfC", "Bf" + last),
        }[shape]
        chain = "fgh"[:wrappers + 1]
        helper = {"log": ("X",), "branch": ("X", "Y"), "early": ("", "X")}[variant]
        p = {"r": root, **{a: (b,) for a, b in zip(chain, chain[1:])}, chain[-1]: helper}
        yield Case(f"{shape}-{tail}-{wrappers}-{variant}", "grid", p)

    # Every recursive edge is preceded by an emission in that activation.
    for last in ("", "D"):
        for name, body in {
            "left": {"f": ("", "Xf")},
            "paired": {"f": ("", "XfY")},
            "base": {"f": ("Z", "XfY")},
            "two": {"f": ("", "XfY", "UfV")},
            "mutual": {"f": ("", "XgY"), "g": ("", "UfV")},
            "alternating": {"f": ("A", "Xg"), "g": ("B", "Uf")},
        }.items():
            yield Case(f"{name}-{int(bool(last))}", "recursive", {"r": ("f" + last,), **body})

    # At each level choose one of two sites, with paired labels before/after.
    # A full word has exactly 2*d+1 events. The leaf emits Z.
    for d in range(1, 7):
        chain = "rfghijk"[:d + 1]
        p = {}
        for i, (caller, callee) in enumerate(zip(chain, chain[1:])):
            a, b, c, e = "ABCDEFGHIJKLMNOPQRSTUVWX"[4 * i:4 * i + 4]
            p[caller] = (a + callee + b, c + callee + e)
        yield Case(f"binary-{d}", "scale", {**p, chain[-1]: ("Z",)}, 2 * d + 1)


def reference(case, budget=BUDGET):
    """Least fixed point of finite word sets. No CFG, stack, or depth limit."""
    known = {method: set() for method in case.program}
    while True:
        additions = 0
        for method, alternatives in case.program.items():
            for branch in alternatives:
                prefixes = {""}
                for token in branch:
                    suffixes = {token} if token.isupper() else known[token]
                    if len(prefixes) * len(suffixes) > budget:
                        raise OverflowError("reference product")
                    prefixes = {a + b for a in prefixes for b in suffixes
                                if len(a + b) <= case.limit}
                fresh = prefixes - known[method]
                if len(fresh) + len(known[method]) > budget:
                    raise OverflowError("reference language")
                known[method].update(fresh)
                additions += len(fresh)
        if not additions:
            return known["r"]


def cfg(program):
    """Unique node IDs and one operation per unit. '' forks, '.' returns."""
    ops, edges = {}, defaultdict(list)
    for name, alternatives in program.items():
        ops[name] = ""
        for idx, body in enumerate(alternatives):
            prev = name
            for i, op in enumerate(body + "."):
                pc = f"{name}:{idx}:{i}"
                ops[pc] = op
                edges[prev].append(pc)
                prev = pc
    ids = [op for op in ops.values() if op.isupper()]
    if len(ids) != len(set(ids)) or not ids:
        raise ValueError("one site per log ID, nonempty catalog required")
    if any(t not in program or t == "r" for t in ops.values() if t.islower()):
        raise ValueError("unresolved call or call into root")
    return ops, edges


def language(start, edges, final, limit, budget=BUDGET):
    """All reachable (state, word) pairs up to the horizon, including epsilon."""
    queue = deque()
    seen, accepted = set(), set()

    def add(pair):
        if pair not in seen:
            if len(seen) >= budget:
                raise OverflowError("word/state pair budget")
            seen.add(pair)
            queue.append(pair)

    for node in start:
        add((node, ""))
    while queue:
        node, word = queue.popleft()
        if node in final:
            accepted.add(word)
        for label, target in edges.get(node, ()):
            if len(word) + len(label) <= limit:
                add((target, word + label))
    return accepted, len(seen)


def pushdown(program, depth=DEPTH, budget=BUDGET):
    """Construct reachable control states. A cut has no invented return edge."""
    ops, outgoing = cfg(program)
    start = ("r", ())
    todo = deque([start])
    seen, final, cut = {start}, set(), set()
    edges = defaultdict(set)
    while todo:
        node = todo.popleft()
        pc, stack = node
        op = ops[pc]
        if op == ".":
            if not stack:
                final.add(node)
                continue
            targets = [(stack[-1], stack[:-1])]
        elif op.islower():
            if len(stack) >= depth:
                cut.add(node)
                continue
            targets = [(op, stack + (resume,)) for resume in outgoing[pc]]
        else:
            targets = [(dst, stack) for dst in outgoing[pc]]
        for dst in targets:
            if dst not in seen:
                if len(seen) >= budget:
                    raise OverflowError("configuration budget")
                seen.add(dst)
                todo.append(dst)
            edges[node].add((op if op.isupper() else "", dst))
    return seen, edges, final, cut


def projected(graph, limit, k=None):
    """Diagnostic quotient of the bounded graph. k=None retains all frames."""
    states, edges, final, cut = graph

    def key(node):
        pc, stack = node
        return pc, stack if k is None else stack[-k:] if k else ()

    projected_edges = defaultdict(set)
    for src, arcs in edges.items():
        for label, dst in arcs:
            projected_edges[key(src)].add((label, key(dst)))
    accepted, pairs = language([("r", ())], projected_edges, set(map(key, final)), limit)
    return accepted, {
        "states": len(set(map(key, states))),
        "edges": sum(map(len, projected_edges.values())),
        "pairs": pairs,
        "cut_nodes_before_projection": len(cut),
    }


def match(graph, query, depth=DEPTH, budget=BUDGET):
    """Lazy reachability for ONE word. Budget/depth cuts are inconclusive."""
    if budget < 1 or depth < 0:
        raise ValueError("positive budget and non-negative depth required")
    ops, edges = graph
    todo = [("r", (), 0)]
    visited = set(todo)
    cut = False
    while todo:
        pc, stack, i = todo.pop()
        token = ops[pc]
        if token == ".":
            if not stack:
                if i == len(query):
                    return "possible", len(visited)
                continue
            targets = [(stack[-1], stack[:-1], i)]
        elif token.islower():
            if len(stack) == depth:
                cut = True
                continue
            targets = [(token, stack + (resume,), i) for resume in edges[pc]]
        else:
            if token and (i == len(query) or query[i] != token):
                continue
            targets = [(dst, stack, i + bool(token)) for dst in edges[pc]]
        for nxt in targets:
            if nxt in visited:
                continue
            if len(visited) >= budget:
                cut = True
                continue
            visited.add(nxt)
            todo.append(nxt)
    return ("unknown" if cut else "impossible"), len(visited)
