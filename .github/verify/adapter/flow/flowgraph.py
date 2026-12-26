from src.javagraph import walk
from src.javagraph.dependence import FIELD, Dependences
from src.javagraph.graph import Graph
from src.javagraph.pruning import Pruning


class FlowGraph:
    def __init__(self, snap, parsed):
        self.graph = Graph(snap.project)
        self.pruning, self.dependences = Pruning(self.graph), Dependences(self.graph)

    def slice(self, starts, limit=walk.LIMIT, budget=0):
        usual, walk.LIMIT = walk.LIMIT, limit
        found = walk.Walk(self.dependences, [walk.Start(m, line) for m, line, _, _ in starts])
        walk.LIMIT = usual
        self.fields = {tuple(node[1])[:2] for node in map(self.dependences.nodes.__getitem__, found.best) if node[0] == FIELD}
        return found.cost
