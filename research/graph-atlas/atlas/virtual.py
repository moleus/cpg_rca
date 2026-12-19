from collections import defaultdict, Counter
from .variables import Edge, Graph
from .receiver_graph import augment, augmented, trace

virtual = augmented | {"dispatch"}
extended = virtual | {"container"}


def enrich(g, folder):
    slots = defaultdict(list)
    reads = defaultdict(list)

    def binding(n):
        return (
            n.file,
            n.start,
            n.method,
            n.declaration,
            tuple(sorted(i for i, r in g.back.get(n.id, ()) if r == "use")),
        )

    for i, n in g.nodes.items():
        if n.kind in ("call", "result"):
            slots[n.file, n.line, n.column, n.name, n.kind].append(i)
        if n.kind == "read" and n.declaration:
            reads[binding(n)].append(n)
    added = set()
    counts = Counter()

    def edge(a, b, k):
        if (a, b, k) in added:
            return
        added.add((a, b, k))
        g.edges.append(Edge(a, b, k))
        g.back[b].append((a, k))
        g.out[a].append((b, k))
        counts[k] += 1

    def locate(v, name, kind):
        f, l, c = v
        found = slots.get((f, int(l), int(c), name, kind), [])
        return found[0] if len(found) == 1 else None

    complete = False
    with (folder / "virtual.tsv").open() as f:
        for line in f:
            kind, *fields = line.rstrip("\n").split("\t")
            if kind == "D":
                assert int(fields[0]) == g.errors
                complete = True
                continue
            assert not complete
            name = fields[3]
            call = locate(fields[:3], name, "call")
            if not call:
                counts["unmapped"] += 1
                continue
            if kind == "dispatch":
                impl = locate(fields[4:], name, "result")
                if impl:
                    edge(impl, call, kind)
                else:
                    counts["unmapped"] += 1
                continue
            assert kind == "container"
            obj = [g.nodes[i] for i, r in g.back.get(call, ()) if r == "receiver"]
            if len(obj) != 1 or obj[0].kind != "read" or not obj[0].declaration:
                counts["complex"] += 1
                continue
            receiver = obj[0]
            for n in reads[binding(receiver)]:
                if n.line > g.nodes[call].line:
                    edge(call, n.id, "container")
    assert complete
    return counts


def columns(folder=None):
    from .report import save

    if folder is None:
        from .variable_inputs import base

        folder = base / "receiver" / "SQOOP-481"
    g = augment(Graph(folder))
    enrich(g, folder)

    def at(file, line, name, kind):
        (i,) = [
            n.id
            for n in g.nodes.values()
            if n.file.endswith("/" + file + ".java")
            and n.line == line
            and n.name == name
            and n.kind == kind
        ]
        return i

    sink = at("TableDefWriter", 174, "colType", "read")
    records = []
    for mode, allowed in (
        ("original", augmented),
        ("dispatch", virtual),
        ("collections", extended),
    ):
        routes = g.search([sink], allowed, True, 24)
        for line, name, kind in (
            (198, "colTypes", "local"),
            (210, "getColumnName", "call"),
            (215, "put", "call"),
            (218, "colTypes", "read"),
        ):
            i = at("SqlManager", line, name, kind)
            records.append(
                dict(
                    mode=mode,
                    line=line,
                    source=name,
                    reached=int(i in routes),
                    edges=len(routes[i]) if i in routes else "",
                    trace=trace(g, i, routes[i]) if i in routes else "",
                )
            )
    assert [r["reached"] for r in records] == [0, 0, 0, 0, 1, 0, 0, 1, 1, 1, 1, 1]
    save("column-paths", records)


if __name__ == "__main__":
    columns()
