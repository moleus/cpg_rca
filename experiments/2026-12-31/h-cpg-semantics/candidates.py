"""Static-only candidate generation. No compiler outputs, witnesses or case IDs."""
import json
from pathlib import Path
import sys

K = 2
POLICIES = ("fullname", "call", "binding", "local")


def analyze(graph):
    methods = {m["id"]: m for m in graph["methods"]}
    assert len(methods) == len(graph["methods"]), "ambiguous method identity"
    internal = {k for k, m in methods.items()
                if not m["external"] and not m["name"].startswith("<")}
    bodies = {k for k in internal if not methods[k]["abstract"]}
    types = {t["owner"]: t for t in graph["types"]}

    def slots(full):
        # Match an erased virtual slot on the static owner and its subtypes.
        stem, sep, sig = full.partition(":")
        if not sep or "." not in stem:
            return set()
        owner, name = stem.rsplit(".", 1)
        owners = {owner}
        while True:
            new = {t for t, d in types.items() if owners.intersection(d["parents"])}
            if new <= owners:
                break
            owners.update(new)
        return {target for t in owners & types.keys()
                for n, s, target in types[t]["bindings"] if (n, s) == (name, sig)}

    def rank(pool, full):
        # Concrete before abstract, then exact identity, then lexical tie-break.
        return sorted(pool, key=lambda x: (x not in bodies, x != full, x))

    rows = {}
    for site in graph["sites"]:
        if site["kind"] != "CALL":
            continue
        full, caller = site["full"], site["caller"]
        exact = [full] if full in internal and full != caller else []
        raw = set(site["edges"]) & internal
        virtual = slots(full) if site["dispatch"] == "DYNAMIC_DISPATCH" else set()
        binding = (virtual | raw | set(exact)) & bodies
        via_local = set()
        if len(site["localRef"]) == 1:
            ref = site["localRef"][0]
            via_local = ({ref} | slots(ref)) & bodies
        line = str(site["line"])
        assert line not in rows
        rows[line] = dict(fullname=exact, call=rank(raw, full),
                          binding=rank(binding, full), local=rank(binding | via_local, full))
    return rows


def snapshot(raw, source):
    lines = {n for n, s in enumerate(source.splitlines(), 1) if "// @" in s}
    sites = sorted([s for s in raw["sites"] if s["line"] in lines], key=lambda s: s["line"])
    assert [s["line"] for s in sites] == sorted(lines), "expect exactly one node per marker"
    assert raw["overlays"] == ["base", "controlflow", "typerel", "callgraph"]
    assert all(s["contains"] == [s["caller"]] for s in sites if s["kind"] == "CALL")
    # Omit unrelated library stubs introduced by StackWalker instrumentation.
    # Refuse to drop a single endpoint of a measured edge.
    endpoints = {x for s in sites for x in s["edges"]}
    methods = [m for m in raw["methods"]
               if m["id"].startswith("probe.") or m["id"] in endpoints]
    assert endpoints <= {m["id"] for m in methods}
    return dict(raw, sites=sites, methods=methods)


def write_graph(graph, path):
    with path.open("w") as out:
        print("{", file=out)
        print('  "overlays": ' + json.dumps(graph["overlays"]) + ",", file=out)
        for key in ["methods", "types", "sites"]:
            print('  "' + key + '": [', file=out)
            print(",\n".join("    " + json.dumps(s, sort_keys=True) for s in graph[key]), file=out)
            print("  ]" if key == "sites" else "  ],", file=out)
        print("}", file=out)


if __name__ == "__main__":
    data = snapshot(json.loads(Path(sys.argv[1]).read_text()), Path("fixture/Calls.java").read_text())
    out = Path(sys.argv[2])
    write_graph(data, out / "graph.json")
    (out / "pools.json").write_text(json.dumps(analyze(data), indent=2) + "\n")
