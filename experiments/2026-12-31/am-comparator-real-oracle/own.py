"""Read the actual per-call outputs, then audit historical selection separately."""

import json
from pathlib import Path
import sys


def current(w):
    sys.path.insert(0, str(w / "current/src"))
    from javagraph.reading import read_project
    from javagraph.graph import Graph

    for folder in sorted((w / "src").iterdir()):
        project = read_project(folder)
        graph = Graph(project)
        methods = [
            f"{project.paths[project.method_file[u]]}#{m.start}#{m.name}"
            for u, m in enumerate(project.methods)
        ]
        calls = []
        for u, method in enumerate(project.methods):
            for i, site in enumerate(method.calls):
                targets = graph.targets.of_method[u][i]
                calls.append([methods[u], site.line, site.name, sorted({methods[t] for t in targets})])
        yield folder.name, dict(methods=methods, calls=sorted(calls))


def research(w, label):
    sys.path.insert(0, str(w / label / "research/flow/joern"))
    import compare
    import bench
    from javafacts import M_NAME, M_START, M_CALLS

    store = bench.Store([str(w / "mre.zip")], 10**9)
    store.fresh()
    for case in sorted(store.bugs):
        x = bench.opened(store, case)
        snap, graph = x.snap, x.graph
        ids = [f"{snap.path(m)}#{snap.m(m)[M_START]}#{snap.m(m)[M_NAME]}" for m in range(snap.n)]
        calls, reach = [], []
        for u in range(snap.n):
            targets = snap.targets_of.get(u, ())
            for i, site in enumerate(snap.m(u)[M_CALLS]):
                ts = targets[i] if i < len(targets) else ()
                calls.append([ids[u], site[2], site[0], sorted({ids[t] for t in ts})])
            result = {v for v in range(snap.n) if graph.can_call(u, v)}
            assert result == compare.own_targets(graph, u)
            reach.extend((ids[u], ids[v]) for v in sorted(result))
        expected = [
            (
                ids.index("#".join(map(str, x.b["methods"][a]))),
                ids.index("#".join(map(str, x.b["methods"][b]))),
            )
            for a, b in x.b["edges"]
        ]
        projected = x.real
        filtered = {e for e in expected if graph.can_call(*e) or not bench.through_test(x, *e)}

        def pairs(edges):
            return sorted((ids[u], ids[v]) for u, v in edges)

        yield (
            case,
            dict(
                methods=ids,
                calls=sorted(calls),
                reach=sorted(reach),
                projected=pairs(projected),
                heuristic_only=pairs(filtered),
                kept=pairs(projected & filtered),
            ),
        )


if __name__ == "__main__":
    w = Path(sys.argv[1]).resolve()
    label = sys.argv[2]
    predictions = dict(current(w) if label == "current" else research(w, label))
    assert all(len(set(p["methods"])) == len(p["methods"]) for p in predictions.values())
    print(json.dumps(predictions, sort_keys=True))
