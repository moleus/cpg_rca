"""Call-site regressions with an independent, finite-word acceptance oracle."""

import itertools
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.offline.finite_state_machine import LogFlowExtractor
from src.offline.flow import (
    EntrypointFlowResult, SemanticFlowGraph, SemanticUnit, SemanticUnitKind,
)
from src.offline.log import LogTemplateWithMethod


def unit(node, *, log=False, callee=None, kind=SemanticUnitKind.CALL, calls=None):
    return SemanticUnit(
        node_id=node, kind=kind, code=node, line="1",
        call_node_ids=list(calls if calls is not None else ([node] if log else [])),
        callee_full_names=[callee] if callee else [],
        internal_callee_full_names=[callee] if callee else [],
    )


def graph(method, nodes, edges):
    value = SemanticFlowGraph(f"method:{method}", method, f"start:{method}")
    value.nodes = {node.node_id: node for node in nodes}
    value.return_node_ids = {
        node.node_id for node in nodes if node.kind == SemanticUnitKind.RETURN
    }
    for edge in edges:
        value.add_edge(*edge)
    return value


def ret(node):
    return unit(node, kind=SemanticUnitKind.RETURN)


def template(call, text=None):
    text = text or call
    return LogTemplateWithMethod(call, text, text.split(), len(text.split()), "m", "method:m")


def flow(graphs):
    return EntrypointFlowResult("method:root", "root", "root", semantic_graphs=graphs)


def build(graphs, call_ids, *, context=True, **kwargs):
    return LogFlowExtractor(
        [template(call) for call in call_ids], callsite_context=context, **kwargs,
    ).extract(flow(graphs))


def accepts(machine, word):
    states = machine.start_states
    for symbol in word:
        states = {
            edge.target for edge in machine.transitions
            if edge.source in states and edge.log_call_node_id == symbol
        }
    return bool(states & machine.terminals)


def two_call_sites():
    root = graph("root", [
        unit("A", log=True), unit("c1", callee="helper"), unit("B", log=True),
        unit("c2", callee="helper"), unit("D", log=True), ret("r"),
    ], [
        ("start:root", "A"), ("A", "c1"), ("c1", "B"),
        ("B", "c2"), ("c2", "D"), ("D", "r"),
    ])
    helper = graph("helper", [unit("X", log=True), ret("hret")], [
        ("start:helper", "X"), ("X", "hret"),
    ])
    return {"root": root, "helper": helper}


def test_two_calls_do_not_share_their_returns():
    graphs = two_call_sites()
    legacy = build(graphs, "ABDX", context=False)
    assert accepts(legacy, "AXD")  # The upstream regression was missing this word.
    machine = build(graphs, "ABDX")
    assert accepts(machine, "AXBXD")
    assert not accepts(machine, "AXD")
    assert not accepts(machine, "AXBXBXD")
    assert {edge.log_call_node_id for edge in machine.transitions} == set("ABDX")
    assert len({edge.source for edge in machine.transitions if edge.log_call_node_id == "X"}) == 2


def test_all_words_up_to_six_symbols_match_the_linear_program():
    machine = build(two_call_sites(), "ABDX")
    # This straight-line program emits one exact word. The oracle does not
    # follow FSM edges or reproduce the extraction algorithm.
    for length in range(7):
        for word in itertools.product("ABDX", repeat=length):
            assert accepts(machine, word) == (word == tuple("AXBXD")), word


def test_nested_calls_return_through_both_specific_call_sites():
    graphs = two_call_sites()
    graphs["helper"] = graph("helper", [
        unit("X", log=True), unit("hc", callee="leaf"), unit("Y", log=True), ret("hr"),
    ], [("start:helper", "X"), ("X", "hc"), ("hc", "Y"), ("Y", "hr")])
    graphs["leaf"] = graph("leaf", [unit("Z", log=True), ret("lr")], [
        ("start:leaf", "Z"), ("Z", "lr"),
    ])
    machine = build(graphs, "ABDXYZ")
    assert accepts(machine, "AXZYBXZYD")
    for word in ("AXZYD", "AXZYBZYD", "AXZYYD", "AZXYD"):
        assert not accepts(machine, word)
    assert any(edge.method_full_name == "leaf" for edge in machine.transitions)


def single_call_graph(helper=None):
    graphs = {"root": graph("root", [
        unit("A", log=True), unit("c", callee="helper"), unit("D", log=True), ret("r"),
    ], [("start:root", "A"), ("A", "c"), ("c", "D"), ("D", "r")])}
    if helper is not None:
        graphs["helper"] = helper
    return graphs


@pytest.mark.parametrize("case", ["missing", "dead_end", "depth", "recursion"])
def test_unknown_or_bounded_call_does_not_invent_a_return(case):
    helper = graph("helper", [ret("hr")], [("start:helper", "hr")])
    options = {}
    if case == "missing":
        helper = None
    elif case == "dead_end":
        helper = graph("helper", [unit("dead")], [("start:helper", "dead")])
    elif case == "depth":
        options["max_call_depth"] = 0
    elif case == "recursion":
        helper = graph("helper", [unit("again", callee="helper"), ret("hr")], [
            ("start:helper", "again"), ("again", "hr"),
        ])
    graphs = single_call_graph(helper)
    # Each input previously let an unverified call return and reach D.
    assert accepts(build(graphs, "AD", context=False, **options), "AD")
    machine = build(graphs, "AD", **options)
    assert not accepts(machine, "AD")
    assert not accepts(machine, "A")
    assert any(s.kind == "INCOMPLETE_SEGMENT" for s in machine.states.values())
    assert all(not s.is_terminal for s in machine.states.values() if s.kind == "INCOMPLETE_SEGMENT")


def test_callee_last_log_returns_to_root_without_a_following_log():
    root = graph("root", [unit("c", callee="helper"), ret("r")], [
        ("start:root", "c"), ("c", "r"),
    ])
    helper = graph("helper", [unit("X", log=True), ret("h")], [
        ("start:helper", "X"), ("X", "h"),
    ])
    machine = build({"root": root, "helper": helper}, "X")
    assert accepts(machine, "X")
    assert not machine.diagnostics["interprocedural_limits"]
    assert all(machine.states[s].kind == "RETURN_SEGMENT" for s in machine.terminals)


def test_unordered_logs_are_reported_instead_of_silently_discarding_one():
    root = graph("root", [unit("combined", calls=["A", "B"]), ret("r")], [
        ("start:root", "combined"), ("combined", "r"),
    ])
    machine = build({"root": root}, "AB")
    assert not machine.terminals
    assert not machine.transitions
    assert any("unordered calls" in note for note in machine.diagnostics["interprocedural_limits"])


def test_two_calls_to_same_callee_in_one_unit_need_an_order():
    root = graph("root", [
        unit("combined", callee="helper", calls=["c1", "c2"]), ret("r"),
    ], [("start:root", "combined"), ("combined", "r")])
    helper = graph("helper", [unit("X", log=True), ret("hr")], [
        ("start:helper", "X"), ("X", "hr"),
    ])
    machine = build({"root": root, "helper": helper}, "X")
    assert not machine.terminals
    assert not machine.transitions
    assert any("unordered calls" in note for note in machine.diagnostics["interprocedural_limits"])


def test_condition_after_a_log_is_preserved():
    root = graph("root", [unit("A", log=True), unit("B", log=True), ret("r")], [
        ("start:root", "A"), ("A", "B", "guard"), ("B", "r"),
    ])
    machine = build({"root": root}, "AB")
    assert accepts(machine, "AB")
    between = [s for s in machine.states.values() if s.previous_log_call_node_id == "A"]
    assert between and all("guard" in s.conditions for s in between)


def test_budget_produces_an_incomplete_prefix():
    machine = build(two_call_sites(), "ABDX", max_context_states=2)
    assert not machine.terminals
    assert machine.diagnostics["explored_configurations"] == 2
    assert any("budget" in note for note in machine.diagnostics["interprocedural_limits"])


@pytest.mark.parametrize("options", [
    {"max_call_depth": -1}, {"max_context_states": 0},
    {"max_output_states": 0}, {"max_output_transitions": 0},
])
def test_limits_must_be_valid(options):
    with pytest.raises(ValueError):
        build(two_call_sites(), "ABDX", **options)


def branching_loop(width):
    logs = [f"L{i}" for i in range(width)]
    root = graph("root", [unit("hub"), ret("r")] + [unit(call, log=True) for call in logs], [
        ("start:root", "hub"), ("hub", "r"),
        *[("hub", call) for call in logs], *[(call, "hub") for call in logs],
    ])
    return root, logs


def test_transition_budget_stops_output_growth_before_allocation():
    # 2 653 explored configurations fit the work budget. Their boundary
    # connections require 130 050 transitions, which do not fit the output.
    root, logs = branching_loop(50)
    machine = build({"root": root}, logs, max_context_states=3_000)
    assert machine.diagnostics["explored_configurations"] == 2_653
    assert machine.diagnostics["required_output"] == {"states": 2_601, "transitions": 130_050}
    assert machine.diagnostics["output_status"] == "incomplete_output_budget"
    assert len(machine.states) == 1
    assert not machine.transitions
    assert not machine.terminals
    assert all(state.kind == "INCOMPLETE_SEGMENT" for state in machine.states.values())
    assert any("output budget" in note for note in machine.diagnostics["interprocedural_limits"])
    assert not any("No reachable logger CALL" in warning for warning in machine.warnings)


@pytest.mark.parametrize("option", ["max_output_states", "max_output_transitions"])
def test_each_output_limit_is_enforced_and_the_exact_limit_is_inclusive(option):
    # This fixture has two states and one transition. Exact limits allow it.
    root = graph("root", [unit("A", log=True), ret("r")], [
        ("start:root", "A"), ("A", "r"),
    ])
    machine = build({"root": root}, "A", max_output_states=2, max_output_transitions=1)
    assert accepts(machine, "A")
    assert machine.diagnostics["output_status"] == "within_output_budget"
    # The larger fixture exceeds either limit, so no complete trace is claimed.
    machine = build(two_call_sites(), "ABDX", **{option: 1})
    assert machine.diagnostics["output_status"] == "incomplete_output_budget"
    assert not machine.terminals
    assert len(machine.states) == 1
    assert not machine.transitions


def test_wide_node_cannot_enqueue_work_after_the_configuration_limit():
    root, logs = branching_loop(1_000)
    # Start directly at the wide node so the first processed configuration
    # would enqueue every branch if the budget were checked only on dequeue.
    root.start_node_id = "hub"
    machine = build({"root": root}, logs, max_context_states=1)
    assert machine.diagnostics["explored_configurations"] == 1
    assert machine.diagnostics["peak_pending_configurations"] <= 1
    assert not machine.transitions
    assert not machine.terminals
    assert any("configuration budget" in note for note in machine.diagnostics["interprocedural_limits"])
