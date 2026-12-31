"""Trace one real site. All observer logic runs outside the timed commands."""
from pathlib import Path
from dataclasses import replace
import json
import os
import sys
import networkx as nx

work = Path(sys.argv[1]).resolve()
os.chdir(work)
mode = sys.argv[2]
sys.path.insert(0, str(work / ("base" if mode=="base" else "at/both")))
import builder
from src.offline.flow import EntrypointFlow
from src.offline.method import _label, _attr, _edge_label

graph = nx.node_link_graph(json.loads(Path("graph.json").read_text()), edges="edges")
template, = builder.cpg_parser.build_templates_from_cpg(graph)
owner, site = template.method_node_id, template.call_node_id
extract = builder.LogFlowExtractor([template])


def snapshot(g):
    routes = nx.DiGraph()
    routes.add_node(g.start_node_id)
    routes.add_edges_from((e.source_id, e.target_id) for e in g.edge_list)
    anchors = [n for n, unit in g.nodes.items() if site in unit.call_node_ids]
    incoming = [e for e in g.edge_list if e.target_id in anchors]
    return dict(present=bool(anchors), reachable=any(n in nx.descendants(routes, g.start_node_id) for n in anchors),
                incoming=len(incoming), labeled=sum(bool(e.condition) for e in incoming),
                from_return=sum(g.nodes[e.source_id].kind=="return" for e in incoming if e.source_id in g.nodes))


class Trace(EntrypointFlow):
    def _merge_returns(self, g):
        if g.method_node_id == owner:
            self.before = snapshot(g)
        super()._merge_returns(g)
        if g.method_node_id == owner:
            self.merged = snapshot(g)


def raw(g):
    method = builder.EntrypointFlow(g)._mc.build(owner)
    cfg = nx.DiGraph()
    cfg.add_edges_from((s, t) for s, t, _ in method.cfg_edges)
    parents = {v: u for u in method.ast_node_ids for _, v, e in g.out_edges(u, data=True)
               if _edge_label(e) == "AST"}
    handler = parents[parents[site]]
    assert _attr(g, handler, "CONTROL_STRUCTURE_TYPE") == "CATCH"
    returned, = [c.node_id for c in method.call_sites if _label(g, parents[c.node_id]) == "RETURN"]
    assert cfg.has_edge(returned, parents[returned])
    path = nx.shortest_path(cfg, returned, site)
    assert nx.has_path(cfg, owner, site) and len(path) > 1
    assert any(s.node_id == site for s in method.call_sites)
    return path[0], path[1], len(path)-1


def observed(g, enable):
    t = Trace(g, max_depth=5)
    if enable:
        t.return_log_owners = {owner}
    root, = [r for r in builder.EntrypointDetector(g).detect()
             if r.full_name.endswith(".getOptionObject:java.lang.Object(char)")]
    flow = t.build(root.node_id)
    name, = [n for n, m in flow.semantic_graphs.items() if m.method_node_id == owner]
    real = extract.extract(flow)
    as_owner = extract.extract(replace(flow, entrypoint_full_name=name, entrypoint_node_id=owner))
    root_only = extract.extract(replace(flow, tail_log_target="")) if enable else real
    assert not root_only.transitions
    result = dict(pre_merge=t.before, after_merge=t.merged, after_prune=snapshot(flow.semantic_graphs[name]),
                  root_only_transitions=len(root_only.transitions),
                  owner_as_root_transitions=len(as_owner.transitions), projected_transitions=len(real.transitions))
    return result, real


source, dest, length = raw(graph)
enabled = mode != "base"
result, fsm = observed(graph, enabled)
result["cfg_distance_call_to_logger"] = length
result["physical_call_id"] = site
result["owner_id"] = owner
result["template_static_tokens"] = template.static_count
result["before_serialization"] = len(fsm.transitions)
saved = json.loads(Path(f"at/{mode}/cli/getOptionObject.fsm.json").read_text())
assert saved == json.loads(json.dumps(builder.serialize_fsm(fsm), default=builder._json_default))
result["after_serialization"] = len(saved["transitions"])
if enabled:
    # Remove precisely the existing exceptional successor, preserving AST and DDG.
    keys = [k for k, attrs in graph[source][dest].items() if _edge_label(attrs) == "CFG"]
    assert len(keys) == 1
    graph.remove_edge(source, dest, keys[0])
    without, counterfactual = observed(graph, True)
    result["without_exception_edge"] = len(counterfactual.transitions)
    assert not without["pre_merge"]["reachable"] and not counterfactual.transitions
else:
    assert result["pre_merge"]["from_return"] == 1 and result["pre_merge"]["reachable"]
    assert result["after_merge"]["present"] and not result["after_merge"]["reachable"]
    assert not result["after_prune"]["present"]
print(json.dumps(result, indent=2))
