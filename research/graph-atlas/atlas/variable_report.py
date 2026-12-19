from collections import Counter
from .variables import build, identity, effects, computations
from .flowcheck import load
from .report import save, read
from .data import root


def main():
    variables = load("Variables", "kind name declaration callable line column action")
    lengths = load("Lengths", "kind source source_col name sink sink_col")
    g = build(root / "numbers" / "parent", root / "vars")
    assert not g.errors
    file = "BinaryInputArchive.java"
    nodes = [n for n in g.nodes.values() if n.file == file]
    ids = {n.id for n in nodes}
    accesses = []
    for n in nodes:
        if n.kind not in ("read", "write"):
            continue
        d = g.nodes.get(n.declaration)
        fn = n.method
        if fn == "<init>":
            fn = "BinaryIndex" if n.start < 77 else "BinaryInputArchive"
        accesses.append(
            (
                d.kind if d else "external",
                n.name,
                str(d.line if d else 0),
                fn,
                str(n.line),
                str(n.column),
                n.kind,
            )
        )
    ql = Counter(
        tuple(r.values())
        if int(r["declaration"])
        else ("external", *list(r.values())[1:])
        for r in variables
    )
    assert Counter(accesses) == ql, (Counter(accesses) - ql, ql - Counter(accesses))
    assert len(variables) == 55

    def at(l, c, k):
        return g.locate(file=file, line=int(l), column=int(c), kind=k)

    def source(l, c):
        return at(l, c, "read" if int(l) == 78 else "call")

    def path(a, b, allowed):
        return g.search([a], allowed).get(b)

    def describe(a, p):
        return " ".join([str(a)] + [f"{label}>{i}" for i, label in p])

    for r in lengths:
        a = source(r["source"], r["source_col"])
        b = at(r["sink"], r["sink_col"], "read")
        allowed = identity if r["kind"] == "global" else {"use", "assign"}
        p = path(a, b, allowed)
        assert p and g.nodes[b].name == r["name"], r
        r["witness"] = describe(a, p)
    assert Counter(r["kind"] for r in lengths) == {"global": 20, "local": 4}
    pairs = []
    for n in nodes:
        if not (
            n.kind == "call"
            and n.name in ("readInt", "getInteger")
            or n.kind == "read"
            and n.line == 78
            and n.name in ("maxBuffer", "extraMaxBuffer")
        ):
            continue
        for b in nodes:
            if (
                b.kind != "read"
                or b.line not in (42, 46, 78, 116, 127, 165, 166)
                or b == n
            ):
                continue
            q = {
                r["kind"]
                for r in lengths
                if (n.line, n.column, b.line, b.column)
                == tuple(
                    int(r[k]) for k in ("source", "source_col", "sink", "sink_col")
                )
            }
            for scope, allowed in [("local", {"use", "assign"}), ("global", identity)]:
                p = path(n.id, b.id, allowed)
                pairs.append(
                    dict(
                        source=n.id,
                        sink=b.id,
                        scope=scope,
                        codeql=int(scope in q),
                        graph=int(bool(p)),
                    )
                )
    assert sum(p["codeql"] for p in pairs) == 24
    assert not [p for p in pairs if p["graph"] != p["codeql"]], [
        p for p in pairs if p["graph"] != p["codeql"]
    ]
    guard = at(165, 9, "guard")
    throw = at(166, 13, "throw")
    checks = []
    for l, c in [(35, 41), (41, 13), (123, 19), (112, 19), (96, 16)]:
        a = source(l, c)
        guard_path = path(a, guard, computations)
        plain = path(a, throw, effects - {"control"})
        controlled = path(a, throw, effects)
        assert guard_path and controlled and bool(plain) == (l in (96, 112, 123))
        checks.append(
            dict(
                source=a,
                line=l,
                guard=describe(a, guard_path),
                exception_operand=describe(a, plain) if plain else "",
                any_path=describe(a, controlled),
            )
        )
    assert len(read("numbers")) == 50
    save("variable-nodes", [n._asdict() for n in nodes])
    save(
        "variable-edges",
        [e._asdict() for e in g.edges if e.source in ids and e.dest in ids],
    )
    save("variable-pairs", pairs)
    save("variable-dependence", checks)
    save("codeql-variables", variables)
    save("codeql-lengths", lengths)
    print(len(nodes), len(pairs), Counter(r["kind"] for r in variables))


if __name__ == "__main__":
    main()
