"""Cross-check reverse search by enumerating forward walks on small Java fixtures.

After the build run python -Bm atlas.test_original_witness O SCRATCH.
No code from the analyzed sources is executed.
"""

from collections import defaultdict
from itertools import product

from . import original_witness as audit
from .original_witness_tables import details


def oracle(dump, owner, mode):
    nodes = {}
    graph = defaultdict(list)
    for line in dump:
        parts = line.decode().rstrip("\n").split("\t")
        if parts[0] == "N":
            _, n, _file, _line, m, op, name, decl = parts
            nodes[int(n)] = (int(m), op, name, int(decl))
        if parts[0] == "E":
            _, a, b, edge = parts
            if edge in ("voidReceiver", "indexedBuffer") or (
                mode == "values" and edge in ("receiver", "unresolvedReceiver")
            ):
                continue
            graph[int(a)].append((edge, int(b)))
    roots = {
        n for n, (_, op, name, _) in nodes.items() if op == "call" and name == "error"
    }
    assert len(roots) == 1
    best = dict.fromkeys(audit.rules, -1)

    def accept(rule, d):
        if best[rule] < 0 or best[rule] > d:
            best[rule] = d

    def search(path, edges):
        if path[-1] in roots:
            accept("shortest", len(edges))
            for i, n in enumerate(path[1:-1], 1):
                _, kind, _, _ = nodes[n]
                if kind in ("static", "instance") and edges[i - 1 : i + 1] == [
                    "store",
                    "load",
                ]:
                    assert nodes[path[i - 1]][3] == nodes[path[i + 1]][3] == n
                    accept(kind, len(edges))
                    if len(path) == len(set(path)):
                        accept(kind + "_simple", len(edges))
        if len(edges) < 24:
            for e, dest in graph[path[-1]]:
                search([*path, dest], [*edges, e])

    for n, (m, op, _, _) in nodes.items():
        if m == owner and op in ("read", "write", "op", "literal", "local", "call"):
            search([n], [])
    return best


def tests():
    for field, sets, observe in product(
        ["static int f;", "int f;"],
        [
            "void set(){ f=source(); }",
            "void set(){ int f=source(); }",
            "int via(){return source()+f;} void set(){ f=via(); }",
            "int via(){return source()+f;} void set(){ f=via(); } void alt(){f=~~~~~~~~~~source();}",
        ],
        [
            "f",
            "source()+f",
            "~~~~~~~~~~~~~~f",
            "~~~~~~~~~~~~~~~~~~f",
            "~~~~~~~~~~~~~~~~~~~f",
            "via()",
        ],
    ):
        if observe == "via()" and "int via" not in sets:
            continue
        yield field + sets, "error(" + observe + ");"
    yield (
        "static int f; static class B{static int f;} void set(){B.f=source();}",
        "error(f);",
    )
    yield "static int a; int b; void set(){a=source();b=a;}", "error(b);"
    yield "static int a; int b; void set(){b=source();a=b;}", "error(a);"
    yield "static Integer f; void set(){f=source();}", "error(f.intValue());"
    yield "static Integer f; void set(){f=source();}", "error(f.unresolved());"
    yield "int id(int n){return n;}", "error(id(source()));"
    yield "int id(int n){return n;} void set(){id(source());}", "error(id(1));"
    yield "", "int a=0;a=source();error(a);"


def nested(worker):
    source = b"""class V {
int source(){return 9;}
void error(int n){}
void run(){
  Runnable r=new Runnable(){
    public void run(){error(source());}
  };
}
class Outside { void run(){error(0);} }
}"""
    outer, inner = "V.java:4-8 run", "V.java:6-6 run"
    seed = {"anchors": [outer], "stack": [inner]}
    rec = audit.Record([audit.source_key])
    stats = worker.run({"V.java": source}, seed, lambda f: True, rec)
    assert not stats["syntax"] and not stats["diagnostics"]
    assert stats["logMethods"] == stats["frameMethods"] == stats["logs"] == 1
    assert dict(rec.roots.values()) == {outer: 1, inner: 3}
    audit.check_roots(seed, rec.roots.values(), [])
    assert audit.activated({outer: 1, inner: 2, "V.java:9-9 run": 2}) == {
        outer: 1,
        inner: 3,
        "V.java:9-9 run": 2,
    }
    print("nested, joint and out-of-range roles verified")


def main():
    rows = []
    worker = audit.full.coverage.Worker(heap=768, cpus=1, extra=True)
    try:
        nested(worker)
        for i, (decl, body) in enumerate(tests(), 1):
            text = "\n".join(
                [
                    "class V {",
                    "int source(){return 9;}",
                    "void error(int n){}",
                    decl,
                    "void observe(){" + body + "}",
                    "}",
                ]
            )
            raw = []
            stats = worker.run(
                {"V.java": text.encode()},
                {"anchors": ["V.java:5-5 observe"]},
                lambda f: True,
                raw.append,
                dump=True,
            )
            assert not stats["syntax"] and bool(stats["diagnostics"]) == (
                "unresolved" in body
            )
            rec = audit.Record([audit.source_key])
            for line in raw:
                rec(line)
            (owner,) = rec.by_name[audit.source_key.encode()]
            for item in audit.project(
                rec, [{"method": audit.source_key, **rec.by_id[owner]}]
            ):
                mode = item["mode"]
                actual = {k: len(v) - 1 for k, v in item["paths"].items()}
                assert actual == oracle(raw, owner, mode), (i, mode, actual)
                meta = details(item["paths"]["shortest"])
                if "unresolved" in body:
                    assert meta["unresolvedReceiver"] == (mode == "receiver")
                if "id(1)" in body:
                    assert meta["different_site"] == 1
                if "a=0" in body:
                    assert meta["touch_local"] == 1 and not meta["local"]
                rows.append(
                    {
                        "test": i,
                        "mode": mode,
                        **actual,
                        "unresolvedReceiver": meta["unresolvedReceiver"],
                        "different_site": meta["different_site"],
                        "access_only": meta["access_only"],
                    }
                )
    finally:
        worker.close()
    assert len(rows) == 104
    audit.orig.save(audit.work / "oracle.csv", rows)
    print("Forward enumeration agrees on", len(rows) * len(audit.rules), "distances")


if __name__ == "__main__":
    main()
