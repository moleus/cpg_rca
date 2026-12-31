"""Static projections of a loaded MultiDiGraph. No use of javac or labels here."""
from collections import Counter, defaultdict

import networkx as nx


def attr(graph, node, key):
    return graph.nodes[node].get(key, "").strip('"')


def out(graph, node, label, kind):
    return [t for _, t, e in graph.out_edges(node, data=True)
            if e["label"] == f'"{label}"' and attr(graph, t, "label") == kind]


def bounded(ids, names, field, limit):
    """Deduplicate by ID, prefer field match, then full name. No guessed padding."""
    return tuple(sorted(set(ids), key=lambda i: (names[i] != field, names[i], i))[:limit])


def collect(graph):
    from src.offline.entrypoint import EntrypointDetector
    from src.offline.flow import EntrypointFlow

    detector = EntrypointDetector(graph)
    methods = detector._collect_internal_methods()
    index = EntrypointFlow(graph)._fn_index
    names = {m: detector._attr(m, "FULL_NAME") for m in methods}
    assert index == {name: m for m, name in names.items()}
    duplicates = Counter(names.values())
    abstract = {m for m in methods if any(
        attr(graph, x, "MODIFIER_TYPE") == "ABSTRACT" for x in out(graph, m, "AST", "MODIFIER"))}
    ownership = defaultdict(list)
    for m in methods:
        for c in out(graph, m, "CONTAINS", "CALL"):
            ownership[c].append(m)
    assert all(len(owners) == 1 for owners in ownership.values())

    # parent type name -> descendants. The DOT has TYPE_DECL -> TYPE and
    # TYPE_DECL -> BINDING. Resolve the latter's exact METHOD_FULL_NAME.
    types = nx.DiGraph()
    bindings = defaultdict(list)
    for node in graph:
        if attr(graph, node, "label") != "TYPE_DECL":
            continue
        owner = attr(graph, node, "FULL_NAME")
        types.add_node(owner)
        for parent in out(graph, node, "INHERITS_FROM", "TYPE"):
            types.add_edge(attr(graph, parent, "TYPE_DECL_FULL_NAME"), owner)
        for b in out(graph, node, "BINDS", "BINDING"):
            name = detector._attr(b, "METHOD_FULL_NAME")
            if name in index and duplicates[name] == 1:
                key = owner, attr(graph, b, "NAME"), attr(graph, b, "SIGNATURE")
                bindings[key].append(index[name])

    rows = {}
    for c, (caller,) in ownership.items():
        field = detector._attr(c, "METHOD_FULL_NAME")
        legacy = [index[field]] if field in index and index[field] != caller else []
        native = out(graph, c, "CALL", "METHOD")
        direct = [m for m in native if m in names and index.get(names[m]) == m and m != caller]
        bodies = [m for m in direct if m not in abstract]
        via_binding = []
        declared = field.partition(":")[0].rpartition(".")[0]
        if attr(graph, c, "DISPATCH_TYPE") == "DYNAMIC_DISPATCH" and declared in types:
            for sub in nx.descendants(types, declared):
                key = sub, attr(graph, c, "NAME"), attr(graph, c, "SIGNATURE")
                via_binding.extend(m for m in bindings.get(key, []) if m != caller and m not in abstract)
        rows[c] = dict(caller=caller, field=field, native=native, lookup=legacy,
                       direct=direct, concrete=bodies, binding=via_binding, union=bodies + via_binding)
    baseline = detector._build_call_graph(methods)
    assert set(baseline) == set(methods)
    assert set(baseline.edges) == {(row["caller"], m) for row in rows.values() for m in row["lookup"]}
    ordinary = {c: r for c, r in rows.items() if not attr(graph, c, "NAME").startswith("<")}
    # Confirm that dropping operators and generated calls did not alter the base topology.
    assert set(baseline.edges) == {(row["caller"], m) for row in ordinary.values() for m in row["lookup"]}
    return ordinary, names, abstract


def project(rows, names, policy, cap):
    return {c: bounded(row[policy], names, row["field"], cap) for c, row in rows.items()}


def topology(rows, candidates):
    return {(rows[c]["caller"], dest) for c, targets in candidates.items() for dest in targets}


def difference(a, b):
    return {"added": len(b - a), "dropped": len(a - b)}


def describe(rows, names, abstract, policy, cap):
    selected = project(rows, names, policy, cap)
    baseline = project(rows, names, "lookup", cap)
    direct = project(rows, names, "concrete", cap)
    pairs = {(c, m) for c, choices in selected.items() for m in choices}
    before = {(c, m) for c, choices in baseline.items() for m in choices}
    body = {(c, m) for c, choices in direct.items() for m in choices}
    edges = topology(rows, selected)
    return {
        "budget": cap, "sites": len(rows),
        "nonempty": sum(bool(t) for t in selected.values()),
        "ambiguous": sum(len(t) > 1 for t in selected.values()),
        "distinct_before_cap": sum(len(set(r[policy])) for r in rows.values()),
        "duplicate_site_target_events": sum(len(r[policy]) - len(set(r[policy])) for r in rows.values()),
        "site_target_pairs": len(pairs),
        "abstract_pairs": sum(m in abstract for c, m in pairs),
        "distinct_targets": len({m for _, m in pairs}),
        "pairs_vs_lookup": difference(before, pairs),
        "pairs_vs_concrete": difference(body, pairs),
        "method_vertices": len(names), "incident_methods": len({m for edge in edges for m in edge}),
        "method_edges": len(edges), "edges_vs_lookup": difference(topology(rows, baseline), edges),
        "parallel_site_pairs_collapsed": len(pairs) - len(edges),
    }
