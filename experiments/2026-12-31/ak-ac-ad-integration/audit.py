"""Audit actual FLOW construction on every method, including methods outside CLI roots.
The output of this script is PRIVATE scratch data, never a published report.
"""
from collections import Counter
import json
import os
from pathlib import Path
import sys
import networkx as nx

work, variant = Path(sys.argv[1]).resolve(), sys.argv[2]
os.chdir(work)
sys.path[:0] = [str(work / variant), str(work / "ad")]
import builder
from src.offline.flow import EntrypointFlowResult
from projection import out, attr
from score import oracle, align

graph = nx.node_link_graph(json.loads(Path("graph.json").read_text()), edges="edges")
flow = builder.EntrypointFlow(graph, max_depth=5)
detect = builder.EntrypointDetector(graph)
names = {nid: name for name, nid in flow._fn_index.items()}
methods = detect._collect_internal_methods()
assert set(names) == set(methods) and len(names) == 254
abstract = {m for m in names if any(attr(graph, a, "MODIFIER_TYPE") == "ABSTRACT"
                                   for a in out(graph, m, "AST", "MODIFIER"))}
rows = {}
for m in names:
    for c in out(graph, m, "CONTAINS", "CALL"):
        if not attr(graph, c, "NAME").startswith("<"):
            assert c not in rows
            rows[c] = {"caller": m}

decl, all_sites, overrides = oracle(graph, names, abstract)
sites = [s for s in all_sites if s.caller in decl]
matched, status = align(graph, rows, decl, sites)
assert len(matched) == len(sites) == 836 and len(rows) == 866
assert len(all_sites) == 845 and sum(s.target in decl for s in sites) == 411
assert sum(s.kind == "abstract" for s in sites) == 1
by_id = {c: s for s, c in matched.items()}
records, units = {}, {}
result = EntrypointFlowResult("", "", "")

for mid, caller in names.items():
    method = flow._mc.build(mid)
    semantic = flow._build_semantic_graph(method)
    result.semantic_graphs[caller] = semantic
    emitted, implementations = {}, {}
    for call in method.call_sites:
        c = call.node_id
        field = call.method_full_name
        direct = out(graph, c, "CALL", "METHOD")
        if variant != "base":
            assert call.native_method_ids == tuple(dict.fromkeys(direct))
        if variant == "ac":
            emitted[c] = list(flow._targets.for_site(caller, call))
        else:
            emitted[c] = [field] if field else []
        if variant == "hybrid":
            bodies = flow._implementations(caller, call)
            if bodies:
                implementations[c] = bodies
        else:
            bodies = [f for f in emitted[c] if f in flow._fn_index and flow._fn_index[f] not in abstract]
        if c not in by_id:
            continue
        site = by_id[c]
        assert c not in records and decl[site.caller] == rows[c]["caller"] == mid
        truth = names[decl[site.target]] if site.target in decl else None
        internal = [f for f in emitted[c] if f in flow._fn_index]
        native = {names[d] for d in direct if d in names and d != mid and d not in abstract}
        if variant != "base":
            assert bodies == sorted(native, key=lambda x: (x != field, x))[:2]
        records[c] = dict(caller=caller, field=field, truth=truth, kind=site.kind,
                          dispatch=site.dispatch, internal=internal, bodies=bodies,
                          overrides=sorted(names[m] for m in overrides.get(site.target, ())),
                          native=sorted(native), identifier=site.identifier)
    for unit in semantic.nodes.values():
        ids = unit.call_node_ids
        labels = list(dict.fromkeys(f for c in ids for f in emitted[c]))
        assert labels == unit.callee_full_names
        assert [f for f in labels if f in flow._fn_index] == unit.internal_callee_full_names
        assert getattr(unit, "implementation_candidates", {}) == {
            c: implementations[c] for c in ids if c in implementations}

assert set(records) == set(by_id)
# Persist a checkable view of grouped units. Each CLI file must agree with the
# actual resolver, including on nested calls sharing a single semantic anchor.
for caller, method in builder.serialize_flow(result)["methods"].items():
    units[caller] = {node["node_id"]: {k: node[k] for k in (
        "call_node_ids", "callee_full_names", "internal_callee_full_names", "implementation_candidates"
    ) if k in node} for node in method["nodes"]}
structure = dict(roots=[[r.node_id, r.full_name] for r in detect.detect()],
                 edges=sorted(detect._build_call_graph(methods).edges()),
                 alternate=flow.all_entrypoints())
data = dict(records=records, units=units, structure=structure, alignment=dict(Counter(status.values())),
            abstract=sorted(names[m] for m in abstract), methods=sorted(names.values()))
Path(variant + ".audit.json").write_text(json.dumps(data))
print(variant, "audited", len(records), "calls and", len(structure["roots"]), "roots")
