"""Audit upstream boundaries, then challenge the patch with independent controls."""
from collections import Counter, defaultdict
from copy import deepcopy
import json
import os
from pathlib import Path
import sys

import networkx as nx

from check import MODES, read, root_graph, service, traces

sys.path.insert(0, str(Path("patched").resolve()))
import builder
from src.offline.flow import EntrypointFlow, _node_attr, _edge_label


class Observer(EntrypointFlow):
    def _merge_returns(self, g):
        if g.method_full_name != "Cases.mark:void(java.lang.String)":
            self.before = deepcopy(g)
        super()._merge_returns(g)
        if g.method_full_name != "Cases.mark:void(java.lang.String)":
            self.after = deepcopy(g)


def reachable(graph):
    edges = nx.DiGraph()
    edges.add_node(graph.start_node_id)
    edges.add_edges_from((e.source_id, e.target_id) for e in graph.edge_list)
    return nx.descendants(edges, graph.start_node_id)


def classify(g):
    tree = nx.DiGraph()
    tree.add_nodes_from(g)
    tree.add_edges_from((u,v) for u,v,d in g.edges(data=True) if _edge_label(d) == "AST")
    catches = {}
    locations = {}
    for n in g:
        if _node_attr(g, n, "CONTROL_STRUCTURE_TYPE") == "CATCH":
            catches[n] = _node_attr(g, n, "LINE_NUMBER")
        for p in nx.ancestors(tree, n):
            if _node_attr(g, p, "CONTROL_STRUCTURE_TYPE") in {"CATCH", "FINALLY"}:
                assert n not in locations  # these fixtures have no handler inside a handler
                locations[n] = p
    return catches, locations


def audit(g, locations, catches):
    entries = builder.EntrypointDetector(g).detect()
    stats = defaultdict(Counter)
    samples = {}
    direct = next(r for r in entries if r.name == "direct")
    upstream_live = {}
    for mode in MODES:
        os.environ["CPG_RCA_EXCEPTION_EDGES"] = {"on": "1", "typed": "typed"}.get(mode, "0")
        engine = Observer(g, max_depth=5)
        for root in entries:
            result = engine.build(root.node_id)
            expected = read(service(mode, "cases") / (root.name + ".flow.json"))
            payload = json.loads(json.dumps(builder.serialize_flow(result), default=builder._json_default))
            assert payload == expected, root.name
            raw = engine.before
            after = engine.after
            final = result.semantic_graphs[root.full_name]
            retained = reachable(final)
            assert reachable(after) == retained == set(final.nodes)
            # Ignore synthetic ids, but keep the physical anchors they represent.
            phys = {n.removeprefix("pending@") for n in retained}
            before = reachable(raw)
            lost = {n for n in before if raw.nodes[n].kind != "return"
                    and n.removeprefix("pending@") not in phys}
            if mode == "base":
                upstream_live[root.name] = {n for n in before if n not in raw.return_node_ids}
            if mode in {"typed", "on"}:
                assert upstream_live[root.name] <= phys
            if mode != "base":
                # May lose no non-return anchor that was live in the upstream result.
                old = root_graph(root.name, "base")
                assert {n["node_id"] for n in old["nodes"] if n["kind"] != "return"} <= phys
            if mode in {"typed", "on"}:
                assert not lost, (root.name, lost)
            tally = stats[mode]
            tally["reachable_nonreturn_lost"] += len(lost)
            tally["pruned_nonreturn"] += sum(n in lost for n in after.nodes)
            tally["pre_merge_returns"] += sum(u.kind == "return" for u in raw.nodes.values())
            tally["post_merge_edges"] += len(after.edges)
            tally["post_prune_edges"] += len(final.edges)
            tally["cloned_cleanup"] += sum(n.startswith("pending@") for n in retained)
            seen = set()
            for e in final.edge_list:
                key = e.source_id, e.target_id, e.condition
                tally["parallel_if_untyped"] += key in seen
                seen.add(key)
                tally[getattr(e, "transfer", "untyped")] += 1
            if mode != "base":
                continue
            # Before merge, compare repeated projections of actual CFG edges,
            # including evaluation -> RET and statement -> RET.
            method = result.sequence[0].method_graph
            ids = {x: n for n,u in raw.nodes.items() for x in u.raw_cfg_node_ids}
            raw_pairs = Counter((s, t) for s,t,d in g.edges(data=True)
                                if s in ids and t in ids and _edge_label(d) == "CFG")
            tally["raw_repeat_pairs"] += sum(v - 1 for v in raw_pairs.values())
            groups = defaultdict(list)
            for s,t,cond in method.cfg_edges:
                if s in ids and t in ids and ids[s] != ids[t]:
                    groups[ids[s], ids[t], cond].append([_node_attr(g,s,"label"),_node_attr(g,t,"label")])
            for (s,t,_), group in groups.items():
                if len(group) > 1:
                    tally["same_anchor_projection"] += len(group)-1
                    category = "to_RET" if _node_attr(g,t,"label") == "METHOD_RETURN" else "other"
                    tally["same_anchor_" + category] += len(group)-1
                    samples.setdefault("repeated_cfg_projections", {})[root.name] = sorted(group)
            for e in raw.edge_list:
                if e.source_id in raw.return_node_ids:
                    h = locations.get(e.target_id)
                    kind = "normal" if not h else "catch" if h in catches else "finally"
                    if _node_attr(g, e.target_id, "label") == "METHOD_RETURN":
                        kind = "terminal"
                    tally["removed_" + kind] += 1
                    if root.name in {"branch", "direct"}:
                        samples.setdefault(root.name, []).append([raw.nodes[e.source_id].line,kind])
    del os.environ["CPG_RCA_EXCEPTION_EDGES"]
    default = EntrypointFlow(g, max_depth=5)
    for root in entries:
        flow = builder.serialize_flow(default.build(root.node_id))
        assert json.loads(json.dumps(flow, default=builder._json_default)) == read(
            service("base", "cases") / (root.name + ".flow.json"))
    samples["default_equal_roots"] = len(entries)
    os.environ["CPG_RCA_EXCEPTION_EDGES"] = "1"
    # Delete one actual CFG edge, leaving its AST and all other edges intact.
    cut = g.copy()
    (src, dst, key), = [(u,v,k) for u,v,k,d in g.edges(keys=True, data=True)
                     if _edge_label(d)=="CFG" and _node_attr(g,u,"LINE_NUMBER") == "32"
                     and locations.get(v) in catches]
    cut.remove_edge(src, dst, key)
    result = Observer(cut).build(direct.node_id)
    reduced = result.semantic_graphs[direct.full_name]
    assert not any(n.line == "34" for n in reduced.nodes.values())
    samples["cut_direct_catch_reachable"] = False
    # An additional identical raw CFG triple must not create another path.
    dup = g.copy()
    dup.add_edge(src, dst, **g[src][dst][key])
    assert (builder.serialize_flow(Observer(dup).build(direct.node_id)) ==
            builder.serialize_flow(Observer(g).build(direct.node_id)))
    samples["identical_raw_edge_invariant"] = True
    # Remove identical parallel CFG copies. Also remove the direct CALL -> RET
    # shortcut in repeated projections, independently, keeping RETURN -> RET.
    trimmed = g.copy()
    shortcut = g.copy()
    seen_pairs, copies, bypasses = set(), 0, 0
    for u,v,k,d in g.edges(keys=True, data=True):
        if _edge_label(d) != "CFG":
            continue
        if (u,v) in seen_pairs:
            assert list(d) == ["label"]
            trimmed.remove_edge(u,v,k)
            copies += 1
        seen_pairs.add((u,v))
        if (_node_attr(g,u,"label") == "CALL" and _node_attr(g,v,"label") == "METHOD_RETURN"
                and any(_node_attr(g,a,"label") == "RETURN" and _edge_label(attr) == "AST"
                        for a,_,attr in g.in_edges(u, data=True))):
            shortcut.remove_edge(u,v,k)
            bypasses += 1
    assert (copies, bypasses) == (9, 6)
    for label, variant in (("collapsed_copies", trimmed), ("removed_shortcuts", shortcut)):
        same = 0
        for mode in ("base", "typed", "on"):
            os.environ["CPG_RCA_EXCEPTION_EDGES"] = {"base":"0","typed":"typed","on":"1"}[mode]
            engine = EntrypointFlow(variant, max_depth=5)
            for root in entries:
                changed = builder.serialize_flow(engine.build(root.node_id))["methods"][root.full_name]
                original = root_graph(root.name, mode)
                def signature(method):
                    return (set(n["node_id"] for n in method["nodes"]),
                            set(tuple(sorted(e.items())) for e in method["edges"]))
                assert signature(changed) == signature(original)
                same += 1
        samples[label + "_equal_graphs"] = same
    for name in ("bare", "twins", "duplicate"):
        edges = root_graph(name,"on")["edges"]
        group = [e for e in edges if e["target_id"].startswith("return@")]
        assert len({e["source_id"] for e in group}) == 1
        samples[name] = sorted([[e.get("transfer","untyped"),e["condition"],
                                catches.get(e.get("handler_id"),"")] for e in group])
    assert len(samples["twins"]) == 3 and len(samples["bare"]) == len(samples["duplicate"]) == 2
    for n in ("direct", "branch"):
        samples[n].sort()
    return dict(counts=dict(stats), checks=samples)


if __name__ == "__main__":
    assert os.getenv("PYTHONHASHSEED") == "0"
    g = builder.load_cpg(Path("services/cases/export.dot"))
    catches, locations = classify(g)
    output = dict(scores=traces(catches, locations), audit=audit(g, locations, catches))
    Path("observed.json").write_text(json.dumps(output, indent=2, sort_keys=True) + "\n")
