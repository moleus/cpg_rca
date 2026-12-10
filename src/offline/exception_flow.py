"""Opt-in exception paths for Python FLOW results (no effect unless called).

The Joern 4.0.478 Python CFG has two gaps that the FSM inherits:
1. `raise X` has a fall-through CFG edge to the next statement;
2. an `except` handler is entered only from the END of the try body, not from
   the calls inside the body that raise.

`with_exception_paths(flow, graph)` rewrites an EntrypointFlowResult before
LogFlowExtractor runs; the extractor itself is unchanged:
- every method `m` that can raise gets an "exceptional exit" copy `m#exc`
  whose log calls are labelled `<call id>#exc` (pass `exception_templates(...)`
  to LogFlowExtractor and map labels back with `base_call_id`):
  the same units, but normal returns lead nowhere and an uncaught raise leads
  to a new RETURN unit. The original `m` keeps normal returns only; its
  uncaught raises lead nowhere (a two-node sink loop that yields no outcome);
- `raise` loses its fall-through edge; inside a try body it goes to the
  handlers of the innermost enclosing try;
- the Joern edges from the try body into the handler are removed; every call
  in a try body can go to the handlers: an internal call through a twin unit
  that calls `callee#exc`, an external call (not a logger call) directly;
- outside a try body, a call to `callee#exc` in `m#exc` leads to the
  exceptional exit, so an exception continues in the caller's enclosing
  handler; at the top, a synthetic `root#request` accepts both a normal and an
  exceptional end of the request.
Simplifications: exception types are not matched (any handler catches any
exception); only explicit `raise` statements start an exception that can
leave a method; `finally` blocks get no special edges.
"""

from __future__ import annotations

import dataclasses
import html
from typing import Dict, List, Optional, Set, Tuple

import networkx as nx

from src.offline.flow import EntrypointFlowResult, SemanticFlowGraph, SemanticUnit, SemanticUnitKind

EXC = "#exc"
REQUEST = "#request"
LOG_CALL_NAMES = {"info", "warning", "warn", "error", "debug", "critical", "exception", "log"}


def _clean(value) -> str:
    return html.unescape(str(value).strip().strip('"')).strip()


class _TryIndex:
    """Position of CPG nodes relative to TRY structures (from AST edges)."""

    def __init__(self, graph: nx.MultiDiGraph):
        self.g = graph
        self.cache: Dict[str, Tuple[Tuple[str, str], ...]] = {}

    def _ast_parent(self, node: str) -> Optional[str]:
        for parent, _, data in self.g.in_edges(node, data=True):
            if _clean(data.get("label", "")).upper() == "AST":
                return parent
        return None

    def ancestry(self, node: str) -> Tuple[Tuple[str, str], ...]:
        """((try id, 'body' | 'handler' | 'other'), ...), innermost first."""
        if node in self.cache:
            return self.cache[node]
        result: List[Tuple[str, str]] = []
        current = node
        while current is not None and current in self.g:
            parent = self._ast_parent(current)
            if parent is None or _clean(self.g.nodes[parent].get("label", "")) == "METHOD":
                break
            pdata = self.g.nodes[parent]
            if (_clean(pdata.get("label", "")) == "CONTROL_STRUCTURE"
                    and _clean(pdata.get("CONTROL_STRUCTURE_TYPE", "")) == "TRY"):
                cdata = self.g.nodes[current]
                kind = _clean(cdata.get("CONTROL_STRUCTURE_TYPE", ""))
                if _clean(cdata.get("label", "")) == "BLOCK":
                    result.append((parent, "body"))
                elif kind == "CATCH":
                    result.append((parent, "handler"))
                else:
                    result.append((parent, "other"))
            current = parent
        self.cache[node] = tuple(result)
        return self.cache[node]

    def catching_try(self, node: str) -> Optional[str]:
        """The innermost try whose BODY contains the node (handlers do not catch their own raise)."""
        return next((t for t, part in self.ancestry(node) if part == "body"), None)


def _is_raise(unit: SemanticUnit) -> bool:
    code = unit.code.strip()
    return "<operator>.raise" in unit.callee_full_names or code == "raise" or code.startswith("raise ")


def _external_may_raise(unit: SemanticUnit) -> bool:
    for callee in unit.callee_full_names:
        if callee in unit.internal_callee_full_names or callee.startswith("<operator>"):
            continue
        if callee.rsplit(".", 1)[-1] in LOG_CALL_NAMES:
            continue
        return True
    return False


def exception_templates(templates):
    """Templates for LogFlowExtractor: the originals plus a copy per log call for the `#exc` methods."""
    templates = list(templates)
    return templates + [dataclasses.replace(t, call_node_id=str(t.call_node_id) + EXC) for t in templates]


def base_call_id(call_id) -> str:
    """CPG CALL id of an FSM transition label (strips the `#exc` suffix)."""
    return str(call_id).split(EXC, 1)[0]


def with_exception_paths(flow: EntrypointFlowResult, graph: nx.MultiDiGraph) -> EntrypointFlowResult:
    tries = _TryIndex(graph)
    graphs = flow.semantic_graphs

    handlers: Dict[str, Dict[str, List[str]]] = {}
    for name, g in graphs.items():
        by_try: Dict[str, Set[str]] = {}
        for unit_id in g.nodes:
            for t, part in tries.ancestry(unit_id):
                if part == "handler":
                    by_try.setdefault(t, set()).add(unit_id)
        entries: Dict[str, List[str]] = {}
        for t, members in by_try.items():
            preds = {e.target_id: set() for e in g.edge_list}
            for e in g.edge_list:
                preds.setdefault(e.target_id, set()).add(e.source_id)
            first = sorted(u for u in members if preds.get(u, set()) - members)
            if not first:
                first = sorted(members, key=lambda u: (int(g.nodes[u].line or 0)
                                                       if str(g.nodes[u].line).isdigit() else 0, u))[:1]
            entries[t] = first
        handlers[name] = entries

    def targets_of(name: str, unit_id: str) -> List[str]:
        t = tries.catching_try(unit_id)
        return handlers[name].get(t, []) if t else []

    # Which methods can end with an uncaught exception (fixed point).
    can_raise: Dict[str, bool] = {name: False for name in graphs}
    changed = True
    while changed:
        changed = False
        for name, g in graphs.items():
            if can_raise[name]:
                continue
            for unit_id, unit in g.nodes.items():
                if targets_of(name, unit_id):
                    continue
                if _is_raise(unit) or any(can_raise.get(c) for c in unit.internal_callee_full_names):
                    can_raise[name] = True
                    changed = True
                    break

    def rewrite(name: str, exceptional: bool) -> SemanticFlowGraph:
        g = graphs[name]
        new_name = name + EXC if exceptional else name
        out = SemanticFlowGraph(g.method_node_id, new_name, g.start_node_id,
                                input_parameters=list(g.input_parameters),
                                output_parameters=list(g.output_parameters))
        out.nodes = dict(g.nodes)
        if exceptional:
            # The extractor keys log sources by call id, so the copy gets its own labels.
            out.nodes = {uid: dataclasses.replace(u, call_node_ids=[c + EXC for c in u.call_node_ids])
                         for uid, u in g.nodes.items()}
        sink_a, sink_b = f"sink@{new_name}:a", f"sink@{new_name}:b"
        exit_id = f"excret@{new_name}"
        dead_end = exit_id if exceptional else sink_a
        handler_entries = {h for entries in handlers[name].values() for h in entries}
        preds: Dict[str, List[Tuple[str, str]]] = {}
        for e in g.edge_list:
            preds.setdefault(e.target_id, []).append((e.source_id, e.condition))
        for e in g.edge_list:
            source = g.nodes.get(e.source_id)
            if source is not None and _is_raise(source):
                continue  # 1. no fall-through after raise
            if e.target_id in handler_entries and e.source_id in g.nodes:
                t_source = {t for t, part in tries.ancestry(e.source_id) if part == "body"}
                t_target = {t for t, part in tries.ancestry(e.target_id) if part == "handler"}
                if t_source & t_target:
                    continue  # 2. Joern's "end of try body -> handler" edge
            target = e.target_id
            if exceptional and g.nodes.get(target) is not None and g.nodes[target].kind is SemanticUnitKind.RETURN:
                target = sink_a  # the exceptional copy has no normal return
            out.add_edge(e.source_id, target, e.condition)
        for unit_id, unit in g.nodes.items():
            catch = targets_of(name, unit_id)
            if _is_raise(unit):
                for h in catch or [dead_end]:
                    out.add_edge(unit_id, h, "raise")
                continue
            if catch and _external_may_raise(unit):
                for h in catch:
                    out.add_edge(unit_id, h, "exception")
            for callee in unit.internal_callee_full_names:
                if not can_raise.get(callee) or callee not in graphs:
                    continue
                if not catch and not exceptional:
                    continue  # the exception leaves this method: only m#exc models that
                twin_id = f"{unit_id}{EXC}:{callee}"
                out.nodes[twin_id] = dataclasses.replace(
                    unit, node_id=twin_id, call_node_ids=[], callee_full_names=[callee + EXC],
                    internal_callee_full_names=[callee + EXC])
                for source_id, condition in preds.get(unit_id, []):
                    out.add_edge(source_id, twin_id, condition)
                for h in catch or [dead_end]:
                    out.add_edge(twin_id, h, "exception")
        out.add_edge(sink_a, sink_b)
        out.add_edge(sink_b, sink_a)
        if exceptional:
            out.nodes[exit_id] = SemanticUnit(exit_id, SemanticUnitKind.RETURN, "raise (uncaught)", "")
            out.return_node_ids = {exit_id}
        else:
            out.return_node_ids = set(g.return_node_ids)
        return out

    new_graphs: Dict[str, SemanticFlowGraph] = {}
    for name in graphs:
        new_graphs[name] = rewrite(name, False)
        if can_raise[name]:
            new_graphs[name + EXC] = rewrite(name, True)

    root = flow.entrypoint_full_name
    if root not in graphs or not can_raise.get(root):
        return dataclasses.replace(flow, semantic_graphs=new_graphs)
    wrapper = root + REQUEST
    start = f"start@{wrapper}"
    w = SemanticFlowGraph(f"method:{wrapper}", wrapper, start)
    ret = f"return@{wrapper}"
    w.nodes = {
        "call:normal": SemanticUnit("call:normal", SemanticUnitKind.CALL, f"{root}()", "",
                                    callee_full_names=[root], internal_callee_full_names=[root]),
        "call:exception": SemanticUnit("call:exception", SemanticUnitKind.CALL, f"{root}() raises", "",
                                       callee_full_names=[root + EXC],
                                       internal_callee_full_names=[root + EXC]),
        ret: SemanticUnit(ret, SemanticUnitKind.RETURN, "end of request", ""),
    }
    for node in ("call:normal", "call:exception"):
        w.add_edge(start, node)
        w.add_edge(node, ret)
    w.return_node_ids = {ret}
    new_graphs[wrapper] = w
    return dataclasses.replace(flow, entrypoint_full_name=wrapper, semantic_graphs=new_graphs)
