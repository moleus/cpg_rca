"""Python defects of the CPG -> template/FSM pipeline (found by the e21 lab) and their opt-in fixes.

Each test asserts the DEFAULT behaviour (the defect, documented) and the
behaviour with the opt-in fix:
- build_templates_from_cpg(python_block_args=True)   ".format(...)" log templates;
- src/offline/exception_flow.with_exception_paths    `raise` is an exceptional exit and
  every call in a try body can reach the handlers (also across methods).
Shapes follow a Joern 4.0.478 PYTHONSRC export of
research/lab/mutation/subjects/shopflow.py.
"""

import sys
import unittest
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.offline.exception_flow import base_call_id, exception_templates, with_exception_paths  # noqa: E402
from src.offline.finite_state_machine import LogFlowExtractor  # noqa: E402
from src.offline.flow import (  # noqa: E402
    EntrypointFlowResult, SemanticFlowGraph, SemanticUnit, SemanticUnitKind,
)
from src.offline.log import LogTemplateWithMethod, build_templates_from_cpg  # noqa: E402


def q(value):
    return f'"{value}"'


def format_log_cpg():
    """log.info("coupon applied") ; log.info("cart total {}".format(total)).

    Joern lowers the second argument into a BLOCK (ARGUMENT_INDEX 1):
    `tmp5 = "cart total {}"` then `tmp5.format(total)`. The receiver `log`
    has a REACHING_DEF edge from the earlier log call's argument.
    """
    g = nx.MultiDiGraph()
    g.add_node("1", label=q("METHOD"), NAME=q("total"), FULL_NAME=q(":<module>.Catalog.total"))
    # earlier log call
    g.add_node("10", label=q("CALL"), NAME=q("info"), CODE=q('log.info(\\"coupon applied\\")'), LINE_NUMBER=q("82"))
    g.add_node("11", label=q("IDENTIFIER"), NAME=q("log"), CODE=q("log"), ARGUMENT_INDEX=q("0"))
    g.add_node("12", label=q("LITERAL"), CODE=q('\\"coupon applied\\"'), ARGUMENT_INDEX=q("1"))
    # log call with a .format() argument
    g.add_node("20", label=q("CALL"), NAME=q("info"),
               CODE=q('log.info(\\"cart total {}\\".format(total))'), LINE_NUMBER=q("87"))
    g.add_node("21", label=q("IDENTIFIER"), NAME=q("log"), CODE=q("log"), ARGUMENT_INDEX=q("0"))
    g.add_node("22", label=q("BLOCK"), CODE=q('tmp5 = \\"cart total {}\\"'), ARGUMENT_INDEX=q("1"))
    g.add_node("23", label=q("CALL"), NAME=q("<operator>.assignment"), CODE=q('tmp5 = \\"cart total {}\\"'))
    g.add_node("24", label=q("IDENTIFIER"), NAME=q("tmp5"), CODE=q("tmp5"), ARGUMENT_INDEX=q("1"))
    g.add_node("25", label=q("LITERAL"), CODE=q('\\"cart total {}\\"'), ARGUMENT_INDEX=q("2"))
    g.add_node("26", label=q("CALL"), NAME=q("format"), CODE=q('\\"cart total {}\\".format(total)'))
    g.add_node("27", label=q("IDENTIFIER"), NAME=q("tmp5"), CODE=q("tmp5"), ARGUMENT_INDEX=q("0"))
    g.add_node("28", label=q("IDENTIFIER"), NAME=q("total"), CODE=q("total"), ARGUMENT_INDEX=q("1"))
    for parent, child in [("1", "10"), ("10", "11"), ("10", "12"), ("1", "20"), ("20", "21"), ("20", "22"),
                          ("22", "23"), ("23", "24"), ("23", "25"), ("22", "26"), ("26", "27"), ("26", "28")]:
        g.add_edge(parent, child, label=q("AST"))
    g.add_edge("12", "21", label=q("REACHING_DEF"), VARIABLE=q("log"))
    g.add_edge("24", "27", label=q("REACHING_DEF"), VARIABLE=q("tmp5"))
    return g


class RootReturnAfterCalleeLog(unittest.TestCase):
    def graphs(self):
        root = method("root", [unit("u", code="f()", callee="f", internal=True),
                               unit("ret", kind=SemanticUnitKind.RETURN)], [("start@root", "u"), ("u", "ret")])
        f = method("f", [unit("X", log=True), unit("fret", kind=SemanticUnitKind.RETURN)],
                   [("start@f", "X"), ("X", "fret")])
        return {"root": root, "f": f}

    def test_default_mode_never_ends_after_a_callee_log(self):
        self.assertFalse(accepts(machine(self.graphs(), "root", "X", fixed=False), "X"))

    def test_resolve_root_returns_ends_the_request(self):
        self.assertTrue(accepts(machine(self.graphs(), "root", "X", fixed=True), "X"))


class FormatArgumentTemplate(unittest.TestCase):
    def test_default_mode_takes_the_template_of_another_log_call(self):
        # Defect: src/offline/log.py:_arg_nodes skips BLOCK children, so the
        # literal "cart total {}" is never reached.
        templates = {t.call_node_id: t.raw_template for t in build_templates_from_cpg(format_log_cpg())}
        self.assertEqual(templates.get("20"), "coupon applied <*>")

    def test_fixed_mode_gives_the_format_string_template(self):
        templates = {t.call_node_id: t.raw_template
                     for t in build_templates_from_cpg(format_log_cpg(), python_block_args=True)}
        self.assertEqual(templates.get("20"), "cart total <*>")
        self.assertEqual(templates.get("10"), "coupon applied <*>")


# ── exception paths ────────────────────────────────────────────────────────


def try_cpg(method_id, try_id, body, handler, outside=()):
    """AST: METHOD -> TRY -> BLOCK(body units) and TRY -> CATCH -> BLOCK(handler units)."""
    g = nx.MultiDiGraph()
    g.add_node(method_id, label=q("METHOD"))
    g.add_node(try_id, label=q("CONTROL_STRUCTURE"), CONTROL_STRUCTURE_TYPE=q("TRY"))
    g.add_node(try_id + "b", label=q("BLOCK"), ORDER=q("1"))
    g.add_node(try_id + "c", label=q("CONTROL_STRUCTURE"), CONTROL_STRUCTURE_TYPE=q("CATCH"))
    g.add_node(try_id + "cb", label=q("BLOCK"))
    for a, b in [(method_id, try_id), (try_id, try_id + "b"), (try_id, try_id + "c"), (try_id + "c", try_id + "cb")]:
        g.add_edge(a, b, label=q("AST"))
    for unit_id in body:
        g.add_node(unit_id, label=q("CALL"))
        g.add_edge(try_id + "b", unit_id, label=q("AST"))
    for unit_id in handler:
        g.add_node(unit_id, label=q("CALL"))
        g.add_edge(try_id + "cb", unit_id, label=q("AST"))
    for unit_id in outside:
        g.add_node(unit_id, label=q("CALL"))
        g.add_edge(method_id, unit_id, label=q("AST"))
    return g


def unit(node, kind=SemanticUnitKind.CALL, code="", callee=None, log=False, internal=False):
    return SemanticUnit(node_id=node, kind=kind, code=code or node, line="1",
                        call_node_ids=[node] if log else [],
                        callee_full_names=[callee] if callee else [],
                        internal_callee_full_names=[callee] if internal else [])


def method(name, units, edges):
    g = SemanticFlowGraph(f"method:{name}", name, f"start@{name}")
    g.nodes = {u.node_id: u for u in units}
    g.return_node_ids = {u.node_id for u in units if u.kind == SemanticUnitKind.RETURN}
    for edge in edges:
        g.add_edge(*edge)
    return g


def machine(graphs, root, logs, cpg=None, fixed=None):
    """fixed (default: cpg given) = the opt-in fixes: exception paths and resolve_root_returns."""
    fixed = cpg is not None if fixed is None else fixed
    flow = EntrypointFlowResult("method:root", "root", root, semantic_graphs=graphs)
    templates = [LogTemplateWithMethod(c, "m", "method:m", c, [c], 1) for c in logs]
    if cpg is not None:
        flow = with_exception_paths(flow, cpg)
        templates = exception_templates(templates)
    return LogFlowExtractor(templates, resolve_root_returns=fixed).extract(flow)


def accepts(fsm, word):
    states = set(fsm.start_states)
    for symbol in word:
        states = {t.target for t in fsm.transitions
                  if t.source in states and base_call_id(t.log_call_node_id) == symbol}
    return bool(states & fsm.terminals)


RAISE = dict(kind=SemanticUnitKind.CALL, code="raise ValueError()", callee="<operator>.raise")


def one_method():
    # A ; try: R=raise ; B ; except: H ; C   -- edges as Joern exports them
    units = [unit("A", log=True), unit("R", **RAISE), unit("B", log=True), unit("H", log=True),
             unit("C", log=True), unit("ret", kind=SemanticUnitKind.RETURN)]
    edges = [("start@root", "A"), ("A", "R"), ("R", "B"), ("B", "H"), ("B", "C"), ("H", "C"), ("C", "ret")]
    return {"root": method("root", units, edges)}, try_cpg("m", "t", ["R", "B"], ["H"], ["A", "C", "ret"])


class RaiseIsAnExceptionalExit(unittest.TestCase):
    def test_default_mode_falls_through_after_raise(self):
        graphs, _ = one_method()
        fsm = machine(graphs, "root", "ABHC")
        self.assertTrue(accepts(fsm, "ABC"))   # defect: B runs after the raise
        self.assertFalse(accepts(fsm, "AHC"))  # defect: the raise cannot reach the handler

    def test_fixed_mode_goes_from_raise_to_the_handler(self):
        graphs, cpg = one_method()
        fsm = machine(graphs, "root", "ABHC", cpg)
        self.assertTrue(accepts(fsm, "AHC"))
        self.assertFalse(accepts(fsm, "ABC"))
        self.assertFalse(accepts(fsm, "ABHC"))


def two_methods():
    # caller: A ; try: f() ; B ; except: H ; C      f: X ; raise ; Y
    caller = method("root", [unit("A", log=True), unit("u", code="f()", callee="f", internal=True),
                             unit("B", log=True), unit("H", log=True), unit("C", log=True),
                             unit("ret", kind=SemanticUnitKind.RETURN)],
                    [("start@root", "A"), ("A", "u"), ("u", "B"), ("B", "H"), ("B", "C"), ("H", "C"),
                     ("C", "ret")])
    callee = method("f", [unit("X", log=True), unit("R", **RAISE), unit("Y", log=True),
                          unit("fret", kind=SemanticUnitKind.RETURN)],
                    [("start@f", "X"), ("X", "R"), ("R", "Y"), ("Y", "fret")])
    cpg = try_cpg("m", "t", ["u", "B"], ["H"], ["A", "C", "ret"])
    cpg.add_node("mf", label=q("METHOD"))
    for node in ("X", "R", "Y", "fret"):
        cpg.add_node(node, label=q("CALL"))
        cpg.add_edge("mf", node, label=q("AST"))
    return {"root": caller, "f": callee}, cpg


class ExceptionCrossesMethods(unittest.TestCase):
    def test_default_mode_returns_normally_from_a_raising_callee(self):
        graphs, _ = two_methods()
        fsm = machine(graphs, "root", "ABHCXY")
        self.assertTrue(accepts(fsm, "AXYBC"))
        self.assertFalse(accepts(fsm, "AXHC"))

    def test_fixed_mode_continues_in_the_callers_handler(self):
        graphs, cpg = two_methods()
        fsm = machine(graphs, "root", "ABHCXY", cpg)
        self.assertTrue(accepts(fsm, "AXHC"))
        self.assertFalse(accepts(fsm, "AXYBC"))
        self.assertFalse(accepts(fsm, "AXBC"))

    def test_fixed_mode_uncaught_raise_ends_the_request(self):
        # root: A ; f()   (no try)  ->  the request may end right after X
        root = method("root", [unit("A", log=True), unit("u", code="f()", callee="f", internal=True),
                               unit("C", log=True), unit("ret", kind=SemanticUnitKind.RETURN)],
                      [("start@root", "A"), ("A", "u"), ("u", "C"), ("C", "ret")])
        graphs, cpg = two_methods()
        graphs["root"] = root
        fsm = machine(graphs, "root", "ACXY", cpg)
        self.assertTrue(accepts(fsm, "AX"))
        self.assertFalse(accepts(fsm, "AXC"))
        self.assertFalse(accepts(fsm, "AXYC"))


if __name__ == "__main__":
    unittest.main()
