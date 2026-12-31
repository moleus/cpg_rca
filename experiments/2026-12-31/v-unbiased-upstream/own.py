"""Adapter for the pinned repository graph. No expected targets are read."""
import itertools
import json
from pathlib import Path
import sys
from types import SimpleNamespace


def build(folder):
    import bench
    from flowgraph import FlowGraph
    from javafacts import M_NAME, M_START
    from snapshot import Snapshot

    files = sorted(folder.rglob('*.java'))
    facts = [bench.parse_file(path.read_bytes()) for path in files]
    snap = Snapshot([(str(path.relative_to(folder)), fact[0]) for path, fact in zip(files, facts)])
    snap.build(False)
    graph = FlowGraph(snap, [fact[1] for fact in facts])
    ids = [f'{snap.path(m)}#{snap.m(m)[M_START]}#{snap.m(m)[M_NAME]}' for m in range(snap.n)]
    if len(set(ids)) != len(ids):
        raise ValueError(f'collision in {folder.name}')
    return snap, graph, ids


def predict(source, code, historical):
    sys.path.insert(0, str(code / 'research' / 'flow'))
    import bench
    for folder in sorted(source.iterdir()):
        snap, graph, ids = build(folder)
        # A controlled input to the historical skipped-frame heuristic, not a trace.
        context = SimpleNamespace(graph=graph, snap=snap, tests=set(), homes=set(),
                                  ran=set(range(snap.n)))
        rows = dict(methods=ids, edges=[], flagged=[], direct=[])
        for u, v in itertools.product(range(snap.n), repeat=2):
            edge = [ids[u], ids[v]]
            if any(v in ts for ts in snap.targets_of.get(u, ())):
                rows['direct'].append(edge)
            if graph.can_call(u, v):
                rows['edges'].append(edge)
            elif historical and bench.through_test(context, u, v):
                rows['flagged'].append(edge)
        yield folder.name, rows


if __name__ == '__main__':
    source, code = map(Path, sys.argv[1:3])
    print(json.dumps(dict(predict(source, code, '--historical' in sys.argv[3:])), sort_keys=True))
