"""Differential checks for source order and edge multiplicity, independent of JSON."""
from dataclasses import asdict
import random
from runpy import run_path

import networkx as nx

original, changed = [run_path(f"{root}/src/offline/method.py")["MethodConstructor"]
                     for root in ("ba", "be")]


def compare(seed):
    rng = random.Random(seed)
    graph = nx.MultiDiGraph()
    nodes = list("mabcdeXYZ")
    rng.shuffle(nodes)
    graph.add_nodes_from(nodes, label='"IDENTIFIER"')
    graph.nodes["m"].update(label='"METHOD"', NAME='"example"')
    for target in "abcde":
        graph.add_edge("m", target, label='"AST"')
    for label in ('"CFG"', '"CDG"', '"REACHING_DEF"', '"REACHING_DEF"'):
        for src, dst in [("a", "b"), ("a", "a"), ("X", "b"), ("b", "X")]:
            graph.add_edge(src, dst, label=label, VARIABLE=str(graph.number_of_edges()))
    for i in range(90):
        graph.add_edge(rng.choice(nodes), rng.choice(nodes), VARIABLE=str(i),
                       label=rng.choice(['"cfg"', '"CDG"', '"REACHING_DEF"', '"ARGUMENT"']))
    ref, trial = original(graph), changed(graph)
    for added in ("", "new"):
        if added:
            graph.add_node(added, label='"LOCAL"')
            graph.add_edge("m", added, label='"AST"')
            graph.add_edge(added, "a", label='"CDG"')
        left = asdict(ref.build("m"))
        right = asdict(trial.build("m"))
        assert left == right, seed
        assert left["pdg_edges"] and left["cfg_edges"]


if __name__ == "__main__":
    for seed in range(40):
        compare(seed)
    print("80 identical MethodGraphs")
