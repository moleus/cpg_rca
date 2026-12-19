from collections import defaultdict, deque, namedtuple
from pathlib import Path
import subprocess

Node = namedtuple("Node", "id file line column method start kind name declaration")
Edge = namedtuple("Edge", "source dest relation")
identity = {"assign", "store", "load", "argument", "use", "yield", "return"}
computations = identity | {
    "transform",
    "condition",
    "option",
    "element",
    "index",
    "dimension",
}
effects = computations | {"control", "operand", "exception"}


receiver_effects = effects | {
    "receiver",
    "unresolvedReceiver",
    "voidReceiver",
    "indexedBuffer",
    "cell",
    "mutation",
}


class Graph:
    def __init__(self, path):
        self.nodes = {}
        self.edges = []
        self.errors = None
        names = {}
        self.out = defaultdict(list)
        self.back = defaultdict(list)
        with (path / "graph.tsv").open() as stream:
            for row in stream:
                tag, *v = row.rstrip("\n").split("\t")
                if tag == "D":
                    self.errors = int(v[0])
                elif tag == "N":
                    i, f, l, c, m, s, k, n, d = v
                    if f not in names:
                        names[f] = str(Path(f).resolve().relative_to(path.resolve()))
                    name = names[f]
                    self.nodes[int(i)] = Node(
                        int(i), name, int(l), int(c), m, int(s), k, n, int(d)
                    )
                else:
                    assert tag == "E"
                    a, b, r = v
                    self.edges.append(Edge(int(a), int(b), r))
                    self.out[int(a)].append((int(b), r))
                    self.back[int(b)].append((int(a), r))
        assert self.errors is not None
        assert (
            self.out.keys() <= self.nodes.keys()
            and self.back.keys() <= self.nodes.keys()
        )
        assert {e.relation for e in self.edges} <= receiver_effects

    def search(self, seeds, allowed=identity, reverse=False, depth=None, skip=None):
        queue = deque(seeds)
        paths = {i: () for i in queue}
        adj = self.back if reverse else self.out
        while queue:
            i = queue.popleft()
            if depth is not None and len(paths[i]) >= depth:
                continue
            for j, label in adj.get(i, ()):
                if skip and skip(i, j, label):
                    continue
                if label in allowed and j not in paths:
                    paths[j] = paths[i] + ((i if reverse else j, label),)
                    queue.append(j)
        return paths

    def locate(self, **criteria):
        match = [
            n.id
            for n in self.nodes.values()
            if all(getattr(n, k) == v for k, v in criteria.items())
        ]
        assert len(match) == 1, (criteria, match)
        return match[0]


def build(path, output, receivers=False):
    path = path.resolve()
    output.mkdir(exist_ok=True, parents=True)
    names = sorted(str(p.relative_to(path)) for p in path.rglob("*.java"))
    assert names
    (path / "paths").write_text("\n".join(names) + "\n")
    subprocess.run(
        ["javac", "-proc:none", "-d", output, "runtime/VariableGraph.java"], check=True
    )
    subprocess.run(
        [
            "java",
            "-Datlas.receivers=" + str(receivers).lower(),
            "-cp",
            output,
            "VariableGraph",
            path,
        ],
        check=True,
    )
    return Graph(path)
