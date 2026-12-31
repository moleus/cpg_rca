"""Optional check of the actual public repository on a minimal CPG projection."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import networkx as nx

BASE = "f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8"
PINS = {
    "entrypoint": "9245d9a6b08e5afb2d3cc6e6007da8b30ef68a93e233d60e56e81fc228960f18",
    "method": "be5d4c5a99aa58ca25b809feb56597d34c194a297d541cf6c5987df0bd5e5927",
    "flow": "117784d125bd92d52c40deca2501a0e9cd2437c2e98575bbe6adebd9d04989d8",
}


def pinned_modules(repo):
    for name, digest in PINS.items():
        path = repo / "src" / "offline" / (name + ".py")
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise RuntimeError(f"Expected {name}.py from {BASE}")
        key = "src.offline." + name
        spec = importlib.util.spec_from_file_location(key, path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[key] = mod
        spec.loader.exec_module(mod)
    return (sys.modules["src.offline.entrypoint"].EntrypointDetector,
            sys.modules["src.offline.flow"].EntrypointFlow)


def quote(value):
    return '"' + value + '"'


def check(repo, out):
    Detector, Flow = pinned_modules(repo)
    data = json.loads((out / "graph.json").read_text())
    pools = json.loads((out / "pools.json").read_text())
    checks = []
    for site in data["sites"]:
        if site["kind"] != "CALL":
            continue
        # One call at a time. Contract AST paths, retain the observed
        # CONTAINS and CALL edges. Mimic the quoted DOT attributes.
        graph = nx.MultiDiGraph()
        for m in data["methods"]:
            graph.add_node(m["id"], label=quote("METHOD"), NAME=quote(m["name"]),
                           FULL_NAME=quote(m["id"]), IS_EXTERNAL=quote(str(m["external"]).lower()))
        caller = site["caller"]
        graph.add_node("site", label=quote("CALL"), NAME=quote(site["name"]),
                       METHOD_FULL_NAME=quote(site["full"]), LINE_NUMBER=quote(str(site["line"])))
        graph.add_edge(caller, "site", label=quote("AST"))
        for owner in site["contains"]:
            graph.add_edge(owner, "site", label=quote("CONTAINS"))
        for callee in site["edges"]:
            graph.add_edge("site", callee, label=quote("CALL"))

        detector = Detector(graph)
        cg = detector._build_call_graph(detector._collect_internal_methods())
        entry = sorted(cg.successors(caller))
        flow = sorted(set(Flow(graph).build(caller).semantic_graphs) - {caller})
        expected = pools[str(site["line"])]["fullname"]
        assert entry == flow == expected, (site, entry, flow, expected)
        checks.append((site["line"], entry, flow))
    assert len(checks) == 20
    print(f"{len(checks)} projected calls agree in both modules, networkx {nx.__version__}")


if __name__ == "__main__":
    check(Path(sys.argv[1]), Path(sys.argv[2]))
