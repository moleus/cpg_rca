from collections import defaultdict
from .variables import Edge, effects

resolved = effects | {"receiver"}
augmented = resolved | {"unresolvedReceiver", "cell", "mutation"}


def augment(g):
    held = defaultdict(list)
    reads = defaultdict(list)
    gets = defaultdict(list)
    puts = defaultdict(list)
    nodes = g.nodes

    def roots(i):
        while nodes[i].kind == "op" and nodes[i].name == "CAST":
            values = [a for a, r in g.back[i] if r == "transform"]
            if len(values) != 1:
                return None
            i = values[0]
        n = nodes[i]
        if n.kind == "read" and n.declaration:
            return n

    def obj(n):
        return (
            n.file,
            n.start,
            n.method,
            n.declaration,
            tuple(sorted(i for i, r in g.back[n.id] if r == "use")),
        )

    for i, n in nodes.items():
        if n.kind == "read" and n.declaration:
            reads[obj(n)].append(n)
        if n.kind != "call":
            continue
        for j, r in g.back.get(i, ()):
            if r not in {"voidReceiver", "indexedBuffer"}:
                continue
            receiver = roots(j)
            if receiver is None:
                continue
            if r == "voidReceiver":
                held[obj(receiver)].append(n)
            else:
                index = next((k for k, t in g.back[i] if t == "operand"), None)
                key = roots(index) if index is not None else None
                if key and nodes[key.declaration].kind == "static":
                    (puts if n.name == "put" else gets)[
                        receiver.declaration, key.declaration
                    ].append(n)

    def edge(a, b, label):
        g.edges.append(Edge(a.id, b.id, label))
        g.back[b.id].append((a.id, label))
        g.out[a.id].append((b.id, label))

    for key, writers in held.items():
        for w in writers:
            for n in reads[key]:
                if w.line < n.line:
                    edge(w, n, "mutation")
    for key, writers in puts.items():
        for w in writers:
            for n in gets[key]:
                if (w.file, w.start) != (n.file, n.start) or w.line < n.line:
                    edge(w, n, "cell")
    return g


def point(n):
    return f"{n.file.rsplit('/', 1)[-1]}@{n.line}.{n.column}/{n.kind}/{n.name}"


def trace(g, i, path):
    return point(g.nodes[i]) + "".join(
        " -" + r + "-> " + point(g.nodes[j]) for j, r in reversed(path)
    )
