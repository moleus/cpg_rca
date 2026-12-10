"""Bounded call-site contexts for synchronous, resolved internal calls.

This mode preserves the return site. It does not prove that a CFG path can run:
guards are annotations, external calls are opaque, and data values are absent.
An analysis limit is an incomplete path, never evidence of a normal return.
"""

from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple

from src.offline.finite_state_machine import (
    ExecutionSegment,
    LogTransition,
    StaticLogFSM,
    _SegmentFacts,
    _ordered_unique,
)
from src.offline.flow import EntrypointFlowResult, SemanticUnitKind
from src.offline.log import LogTemplateWithMethod


# Each frame records the exact caller and semantic call-site node.
Stack = Tuple[Tuple[str, str], ...]


@dataclass(frozen=True)
class _Position:
    method: str
    node: str
    stack: Stack = ()


@dataclass
class _Outcome:
    boundary: Optional[_Position]
    kind: str
    facts: _SegmentFacts = field(default_factory=_SegmentFacts)


class CallsiteContextExtractor:
    """Keep call-site contexts until the root returns or analysis stops.

    The budget counts processed configurations across all boundary walks.
    Recursion is cut at the first recursive re-entry. No recursive return is
    invented. Multiple calls in one semantic unit have no guaranteed order in
    the current FLOW format, so those paths stop with a diagnostic.
    """

    def __init__(
        self,
        templates: Dict[str, LogTemplateWithMethod],
        *,
        max_call_depth: int,
        max_context_states: int,
        max_output_states: int,
        max_output_transitions: int,
    ) -> None:
        if max_call_depth < 0 or min(max_context_states, max_output_states, max_output_transitions) < 1:
            raise ValueError("Call depth must be non-negative and all budgets positive.")
        self.templates = templates
        self.max_call_depth = max_call_depth
        self.max_context_states = max_context_states
        self.max_output_states = max_output_states
        self.max_output_transitions = max_output_transitions
        self.steps = 0
        self.peak_pending = 0
        self.limits: list[str] = []
        self.reached_methods: set[str] = set()
        self.opaque_calls: set[str] = set()

    def extract(self, flow: EntrypointFlowResult) -> StaticLogFSM:
        self.flow = flow
        self.graphs = flow.semantic_graphs
        self.known = set(self.graphs)
        self.call_targets = {
            str(call.node_id): call.method_full_name
            for entry in flow.sequence for call in entry.method_graph.call_sites
        }
        self.successors = {}
        for name, graph in self.graphs.items():
            outgoing = defaultdict(list)
            for edge in graph.edge_list:
                outgoing[edge.source_id].append((edge.target_id, edge.condition))
            self.successors[name] = dict(outgoing)
        fsm = StaticLogFSM(
            flow.entrypoint_node_id, flow.entrypoint_name, flow.entrypoint_full_name,
        )
        fsm.warnings.extend(
            f"entrypoint: {note}" for note in getattr(flow, "entrypoint_resolution", [])
        )
        fsm.diagnostics = {
            "mode": "callsite_context",
            "max_call_depth": self.max_call_depth,
            "max_context_states": self.max_context_states,
            "max_output_states": self.max_output_states,
            "max_output_transitions": self.max_output_transitions,
            "assumptions": [
                "Only synchronous resolved internal calls use call-site contexts.",
                "External calls keep their local CFG continuation; their bodies are not checked.",
                "Conditions are annotations, not solved path constraints.",
                "Exception edges, async tasks, and cross-service causality are not validated.",
            ],
        }
        if not self.templates:
            fsm.warnings.append("Log template catalog is empty.")
            return fsm
        if flow.entrypoint_full_name not in self.graphs:
            fsm.warnings.append("Entrypoint has no semantic graph.")
            return fsm

        # Only explore log contexts that are reachable from this root.
        queue = deque([None])
        outcomes_by_source = {}
        queued = {None}
        while queue:
            source = queue.popleft()
            outcomes = self._walk(source)
            outcomes_by_source[source] = outcomes
            for outcome in outcomes.values():
                target = outcome.boundary
                if target is not None and target not in queued:
                    queued.add(target)
                    queue.append(target)

        self._assemble(fsm, outcomes_by_source)
        fsm.diagnostics.update({
            "analyzed_methods": sorted(self.reached_methods),
            "reachable_log_boundaries": sorted({
                self._call_id(position) for position in queued if position is not None
            }),
            "log_contexts": len(queued) - 1,
            "explored_configurations": self.steps,
            "peak_pending_configurations": self.peak_pending,
            "opaque_external_calls": sorted(self.opaque_calls),
            "interprocedural_limits": self.limits,
        })
        if self.limits:
            fsm.warnings.append("Interprocedural analysis incomplete: " + "; ".join(self.limits))
        if not fsm.transitions and len(queued) == 1:
            fsm.warnings.append("No reachable logger CALL has a supported semantic unit.")
        return fsm

    def _limit(self, message: str) -> None:
        if message not in self.limits:
            self.limits.append(message)

    def _call_id(self, position: _Position) -> str:
        unit = self.graphs[position.method].nodes[position.node]
        return next(str(c) for c in unit.call_node_ids if str(c) in self.templates)

    def _walk(self, source: Optional[_Position]) -> dict:
        facts_at = {}
        queue = deque()
        outcomes = {}

        def enqueue(position, facts, condition=""):
            # Reserve work before copying facts. A wide CFG node must not
            # allocate all its successors after the work budget is exhausted.
            if self.steps + len(queue) >= self.max_context_states:
                self._limit(f"configuration budget {self.max_context_states} reached")
                add(None, "INCOMPLETE_SEGMENT", facts)
                return False
            propagated = facts.copy()
            propagated.add_condition(condition)
            previous = facts_at.get(position)
            if previous is None:
                facts_at[position] = propagated
                queue.append(position)
            elif previous.merge(propagated):
                queue.append(position)
            self.peak_pending = max(self.peak_pending, len(queue))
            return True

        def add(boundary, kind, facts):
            key = (boundary, kind)
            if key not in outcomes:
                outcomes[key] = _Outcome(boundary, kind, facts.copy())
            else:
                outcomes[key].facts.merge(facts)

        def continue_at(position, facts):
            outgoing = self.successors[position.method].get(position.node, [])
            if not outgoing:
                add(None, "INCOMPLETE_SEGMENT", facts)
            for target, condition in outgoing:
                if not enqueue(_Position(position.method, target, position.stack), facts, condition):
                    break

        if source is None:
            graph = self.graphs[self.flow.entrypoint_full_name]
            enqueue(_Position(graph.method_full_name, graph.start_node_id), _SegmentFacts())
        else:
            continue_at(source, _SegmentFacts())

        processed = {}
        while queue:
            position = queue.popleft()
            facts = facts_at[position]
            fingerprint = (tuple(facts.direct_methods), tuple(facts.external_calls), tuple(facts.conditions))
            if processed.get(position) == fingerprint:
                continue
            if self.steps >= self.max_context_states:
                self._limit(f"configuration budget {self.max_context_states} reached")
                add(None, "INCOMPLETE_SEGMENT", facts)
                break
            self.steps += 1
            processed[position] = fingerprint
            self.reached_methods.add(position.method)
            graph = self.graphs[position.method]
            unit = graph.nodes.get(position.node)
            local = facts.copy()

            if unit is not None:
                local.add_unit(unit, self.known)
                self.opaque_calls.update(local.external_calls)
                log_ids = list(dict.fromkeys(
                    str(call) for call in unit.call_node_ids if str(call) in self.templates
                ))
                internal = list(dict.fromkeys(unit.internal_callee_full_names))
                internal_call_ids = {
                    str(call) for call in unit.call_node_ids
                    if self.call_targets.get(str(call)) in internal
                }
                # FLOW has a set of calls, not an execution order for those
                # calls. Do not select one log or treat multiple calls as choices.
                targets_missing = internal and not internal_call_ids and len(unit.call_node_ids) > 1
                if len(log_ids) + max(len(internal), len(internal_call_ids)) > 1 or targets_missing:
                    self._limit(f"unordered calls in {position.method}:{position.node}")
                    add(None, "INCOMPLETE_SEGMENT", local)
                    continue
                if log_ids:
                    add(position, "START_SEGMENT", facts)
                    continue
                if internal:
                    callee = internal[0]
                    local.add_direct_method(callee)
                    active = {position.method, *(name for name, _ in position.stack)}
                    reason = None
                    if callee not in self.graphs:
                        reason = f"missing internal method {callee}"
                    elif callee in active:
                        reason = f"recursive call into {callee}"
                    elif len(position.stack) >= self.max_call_depth:
                        reason = f"call depth limit {self.max_call_depth} at {callee}"
                    if reason is not None:
                        self._limit(reason)
                        add(None, "INCOMPLETE_SEGMENT", local)
                    else:
                        callee_graph = self.graphs[callee]
                        stack = position.stack + ((position.method, position.node),)
                        enqueue(_Position(callee, callee_graph.start_node_id, stack), local)
                    continue

            is_return = position.node in graph.return_node_ids or (
                unit is not None and unit.kind is SemanticUnitKind.RETURN
            )
            if is_return:
                if not position.stack:
                    add(None, "RETURN_SEGMENT", local)
                else:
                    caller, site = position.stack[-1]
                    continue_at(_Position(caller, site, position.stack[:-1]), local)
                continue
            continue_at(position, local)

        if not outcomes:
            self._limit("no observable boundary or return reachable")
            add(None, "INCOMPLETE_SEGMENT", _SegmentFacts())
        return outcomes

    def _assemble(self, fsm: StaticLogFSM, outcomes_by_source: dict) -> None:
        # Count the output before creating its objects. Every boundary can
        # connect each incoming interval to each outgoing interval. A small
        # exploration can therefore produce a much larger transition table.
        incoming_counts = defaultdict(int)
        state_count = 0
        for outcomes in outcomes_by_source.values():
            state_count += len(outcomes)
            for outcome in outcomes.values():
                if outcome.boundary is not None:
                    incoming_counts[outcome.boundary] += 1
        transition_count = sum(
            incoming_counts[source] * len(outcomes)
            for source, outcomes in outcomes_by_source.items() if source is not None
        )
        fsm.diagnostics["required_output"] = {
            "states": state_count, "transitions": transition_count,
        }
        if state_count > self.max_output_states or transition_count > self.max_output_transitions:
            self._limit(
                f"output budget exceeded: requires {state_count} states and {transition_count} transitions; "
                f"limits are {self.max_output_states} states and {self.max_output_transitions} transitions"
            )
            fsm.diagnostics["output_status"] = "incomplete_output_budget"
            # Do not publish a truncated table with normal terminal states.
            # One explicit failure state is always within the positive budget.
            fsm.states["segment:0"] = ExecutionSegment(
                id="segment:0", entrypoint_full_name=self.flow.entrypoint_full_name,
                method_full_name=self.flow.entrypoint_full_name,
                direct_methods=(), external_calls=(), conditions=(),
                previous_log_call_node_id=None, next_log_call_node_id=None,
                is_start=True, is_terminal=False, kind="INCOMPLETE_SEGMENT",
            )
            fsm.diagnostics["state_contexts"] = {"segment:0": {"previous": None, "next": None}}
            return
        fsm.diagnostics["output_status"] = "within_output_budget"
        # Context positions remain in state identity. Public log IDs still
        # identify the physical CPG CALL used by the runtime matcher.
        states_by_source = defaultdict(list)
        incoming = defaultdict(list)
        contexts = {}
        for source, outcomes in outcomes_by_source.items():
            for outcome in outcomes.values():
                state_id = f"segment:{len(fsm.states)}"
                target = outcome.boundary
                fsm.states[state_id] = ExecutionSegment(
                    id=state_id,
                    entrypoint_full_name=self.flow.entrypoint_full_name,
                    method_full_name=(source.method if source else self.flow.entrypoint_full_name),
                    direct_methods=_ordered_unique(outcome.facts.direct_methods),
                    external_calls=_ordered_unique(outcome.facts.external_calls),
                    conditions=_ordered_unique(outcome.facts.conditions),
                    previous_log_call_node_id=self._call_id(source) if source else None,
                    next_log_call_node_id=self._call_id(target) if target else None,
                    is_start=source is None,
                    is_terminal=outcome.kind == "RETURN_SEGMENT",
                    kind=outcome.kind,
                )
                states_by_source[source].append(state_id)
                if target is not None:
                    incoming[target].append(state_id)
                contexts[state_id] = {
                    "previous": self._context(source),
                    "next": self._context(target),
                }
        for source, target_ids in states_by_source.items():
            if source is None:
                continue
            call_id = self._call_id(source)
            template = self.templates[call_id]
            for from_id in incoming[source]:
                for to_id in target_ids:
                    fsm.transitions.append(LogTransition(
                        id=f"log_transition:{len(fsm.transitions)}",
                        source_segment_id=from_id,
                        target_segment_id=to_id,
                        template=template.raw_template,
                        log_call_node_id=call_id,
                        method_full_name=source.method,
                        method_node_id=str(template.method_node_id),
                        static_score=template.static_count,
                    ))
        fsm.diagnostics["state_contexts"] = contexts

    @staticmethod
    def _context(position: Optional[_Position]):
        if position is None:
            return None
        return {
            "method": position.method,
            "node_id": position.node,
            "call_sites": [{"method": method, "node_id": node} for method, node in position.stack],
        }
