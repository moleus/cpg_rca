"""Small independent probes of the overlay on a controlled graph."""
from pathlib import Path
import sys
import networkx as nx

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / "hybrid"))
from src.offline.flow import EntrypointFlow
from src.offline.method import CallSite, native_method_ids


def probe():
    graph = nx.MultiDiGraph()
    for name in ("Root", "Contract", "Zulu", "Beta", "Alpha", "Speculative", "Outside"):
        graph.add_node(name, label='"METHOD"', NAME=f'"{name}"', FULL_NAME=f'"{name}.f:void()"',
                       IS_EXTERNAL='"true"' if name == "Outside" else '"false"')
    graph.add_node("mod", label='"MODIFIER"', MODIFIER_TYPE='"ABSTRACT"')
    graph.add_edge("Contract", "mod", label='"AST"')
    graph.add_node("site", label='"CALL"')
    graph.add_node("binding", label='"BINDING"')
    graph.add_edge("site", "binding", label='"BINDS"')
    graph.add_edge("binding", "Speculative", label='"REF"')
    graph.add_edge("site", "Speculative", label='"REF"')
    flow = EntrypointFlow(graph)

    def bodies(name):
        site = CallSite("site", "f", name+".f:void()", "f()", "1", "1",
                        native_method_ids(graph, "site"))
        return [v.split(".")[0] for v in flow._implementations("Root.f:void()", site)]

    assert bodies("Beta") == []  # no native layer, even for an indexed FQN
    for target in ("Contract", "Outside", "Root"):
        graph.add_edge("site", target, label='"CALL"')
    assert bodies("Contract") == []
    for target in ("Zulu", "Beta", "Alpha", "Alpha"):
        graph.add_edge("site", target, label='"CALL"')
    assert bodies("Contract") == ["Alpha", "Beta"]
    assert bodies("Zulu") == ["Zulu", "Alpha"]
    assert bodies("Outside") == ["Alpha", "Beta"]
    print("Overlay controls passed")


if __name__ == "__main__":
    probe()
