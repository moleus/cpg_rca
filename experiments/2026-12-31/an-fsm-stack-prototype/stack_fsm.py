"""Opt-in interval FSM with matched calls. No change to graph discovery or roots."""
from collections import defaultdict, deque
from dataclasses import dataclass, field

from src.offline.finite_state_machine import ExecutionSegment, LogTransition, _SegmentFacts
from src.offline.flow import SemanticUnit, SemanticUnitKind as Kind


@dataclass
class Procedure:
    entry: str
    exits: set
    units: dict
    edges: dict = field(default_factory=lambda: defaultdict(list))


def procedures(flow, analyzer):
    """Use ordered raw CFG calls when the builder supplies its existing analyzer.

    A source statement such as return f()+f() can lose both calls in _merge_returns.
    Keep the analyzer's target policy, including AC's dispatch choices. Its expansion
    pass excludes self to prevent DFS cycles. An exact declared self call still pushes.
    """
    if analyzer is None:
        for name, g in flow.semantic_graphs.items():
            proc = Procedure(g.start_node_id, g.return_node_ids, g.nodes)
            for e in g.edge_list:
                proc.edges[e.source_id].append((e.target_id, e.condition))
            yield name, proc
        return

    index = analyzer._fn_index
    policy = getattr(analyzer, "_targets", None)
    for entry in flow.sequence:
        method = entry.method_graph
        name = method.full_name
        proc = Procedure(method.method_node_id,
                         {n.node_id for n in method.cfg_nodes if n.label == "METHOD_RETURN"}, {})
        for u, v, condition in sorted(method.cfg_edges):
            proc.edges[u].append((v, condition))
        for site in method.call_sites:
            declared = site.method_full_name
            choices = (policy.for_site(name, site) if policy is not None else (declared,))
            if declared == name and not choices:
                choices = (name,)
            names = list(dict.fromkeys(x for x in choices if x))
            targets = [x for x in names if x in index]
            # An internal declaration with no retained body is not a silent external.
            if not targets and declared in index:
                targets = [declared]
            proc.units[site.node_id] = SemanticUnit(
                node_id=site.node_id, kind=Kind.CALL, code=site.code, line=site.line,
                call_node_ids=[site.node_id], callee_full_names=names,
                internal_callee_full_names=targets)
        yield name, proc


class Exhausted(Exception):
    pass


def build(flow, catalog, fsm, depth, budget, analyzer):
    """Summarize silent paths between exact log configurations.

    A boundary is (method, node, full stack, physical log id). A frame points to the
    after-call phase of the caller node, so even multiple successors stay local.
    """
    root = flow.entrypoint_full_name
    procs = dict(procedures(flow, analyzer))
    if root not in procs:
        fsm.warnings.append("stack: missing root graph")
        return fsm
    known = set(procs)
    warnings = set()
    remaining = budget

    def charge():
        nonlocal remaining
        remaining -= 1
        if remaining < 0:
            raise Exhausted

    def interval(source):
        # Before and after the same call must never be merged, even in a loop.
        work = deque()
        facts = {}
        outcomes = {}

        def visit(pc, values, guard=""):
            charge()
            values = values.copy()
            values.add_condition(guard)
            if pc not in facts:
                facts[pc] = values
            elif not facts[pc].merge(values):
                return
            work.append(pc)

        def finish(kind, target=None, reason=None):
            if reason:
                warnings.add(reason)
            outcomes.setdefault((kind, target), _SegmentFacts()).merge(local)

        if source is None:
            visit((root, procs[root].entry, (), False), _SegmentFacts())
        else:
            visit((*source[:3], True), _SegmentFacts())

        while work:
            pc = work.popleft()
            method, node, stack, after = pc
            proc = procs[method]
            unit = proc.units.get(node)
            local = facts[pc].copy()
            if unit is not None and not after:
                logs = [str(x) for x in unit.call_node_ids if str(x) in catalog]
                targets = unit.internal_callee_full_names
                # In a folded unit, subtract distinct technical operations only.
                # If two user calls may remain, their order is not recoverable.
                operators = sum(x.startswith("<operator>.") for x in unit.callee_full_names)
                multiple = len(unit.call_node_ids) - operators > 1
                if len(logs) > 1 or (logs and targets) or (targets and multiple):
                    finish("INCOMPLETE_SEGMENT", reason="ambiguous semantic unit")
                    continue
                if logs:
                    finish("START_SEGMENT" if source is None else "BETWEEN_LOGS",
                           (method, node, stack, logs[0]))
                    continue
                local.add_unit(unit, known)
                if targets:
                    if len(stack) >= depth:
                        finish("INCOMPLETE_SEGMENT", reason=f"stack depth {depth} reached")
                        continue
                    for callee in targets:
                        charge()
                        if callee not in procs:
                            finish("INCOMPLETE_SEGMENT", reason="missing internal graph")
                            continue
                        frames = (*stack, (method, node))
                        visit((callee, procs[callee].entry, frames, False), local)
                    continue
            if node in proc.exits or (unit and unit.kind == Kind.RETURN):
                if stack:
                    visit((*stack[-1], stack[:-1], True), local)
                else:
                    finish("RETURN_SEGMENT")
                continue
            if not proc.edges.get(node):
                finish("INCOMPLETE_SEGMENT", reason="dangling CFG")
                continue
            for successor, guard in proc.edges[node]:
                visit((method, successor, stack, False), local, guard)
        if not outcomes:
            finish("INCOMPLETE_SEGMENT", reason="no observable boundary or return")
        return outcomes

    todo = deque([None])
    queued = {None}
    incoming = defaultdict(list)
    outgoing = defaultdict(list)
    try:
        while todo:
            src = todo.popleft()
            for (kind, dst), facts in interval(src).items():
                charge()
                sid = f"segment:{len(fsm.states)}"
                fsm.states[sid] = ExecutionSegment(
                    id=sid, entrypoint_full_name=root, method_full_name=src[0] if src else root,
                    direct_methods=tuple(facts.direct_methods), external_calls=tuple(facts.external_calls),
                    conditions=tuple(facts.conditions), previous_log_call_node_id=src[3] if src else None,
                    next_log_call_node_id=dst[3] if dst else None, is_start=src is None,
                    is_terminal=kind == "RETURN_SEGMENT", kind=kind)
                outgoing[src].append(sid)
                if dst is not None:
                    incoming[dst].append(sid)
                    if dst not in queued:
                        queued.add(dst)
                        todo.append(dst)
        for boundary, sources in incoming.items():
            owner, _, _, log_id = boundary
            marker = catalog[log_id]
            for a in sources:
                for b in outgoing[boundary]:
                    charge()
                    fsm.transitions.append(LogTransition(
                        id=f"log_transition:{len(fsm.transitions)}",
                        source_segment_id=a, target_segment_id=b, template=marker.raw_template,
                        log_call_node_id=log_id, method_full_name=owner,
                        method_node_id=str(marker.method_node_id), static_score=marker.static_count))
    except Exhausted:
        # Never pass off a half-connected FSM as a complete artifact.
        fsm.states.clear()
        fsm.transitions.clear()
        warnings.add(f"work budget {budget} exceeded, discarded FSM")
    fsm.warnings.extend("stack: " + w for w in sorted(warnings))
    return fsm
