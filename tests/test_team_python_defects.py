"""Known defects of the CPG -> template/FSM pipeline on Python (found by the e21 lab).

Each test states the expected behaviour and is marked expectedFailure, so it
documents the defect without breaking CI. Remove the marker when fixed.
Shapes are copied from a Joern 4.0.478 PYTHONSRC export of
research/lab/mutation/subjects/shopflow.py (lines 87 and 64-72).
"""

import sys
import unittest
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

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


class FormatArgumentTemplate(unittest.TestCase):
    @unittest.expectedFailure
    def test_format_argument_gives_its_own_template(self):
        # Defect: src/offline/log.py:_arg_nodes skips BLOCK children, so the
        # literal "cart total {}" is never reached. The template then comes from
        # reaching definitions of the receiver: 'coupon applied <*>' on shopflow.
        templates = {t.call_node_id: t.raw_template for t in build_templates_from_cpg(format_log_cpg())}
        self.assertEqual(templates.get("20"), "cart total <*>")


def unit(node, kind=SemanticUnitKind.CALL, code="", callee=None, log=False):
    return SemanticUnit(node_id=node, kind=kind, code=code or node, line="1",
                        call_node_ids=[node] if log else [],
                        callee_full_names=[callee] if callee else [], internal_callee_full_names=[])


class RaiseFallsThrough(unittest.TestCase):
    @unittest.expectedFailure
    def test_log_after_raise_is_unreachable(self):
        # Joern 4.0.478 PYTHONSRC gives `raise X` a CFG edge to the next
        # statement (shopflow line 71 -> loop head at line 63). FLOW keeps it as an
        # ordinary CALL, so the FSM accepts logs that can never follow a raise and
        # has no path to the handler. Expected: `raise` ends the path (an
        # exceptional exit), so the word [A, B] is rejected.
        g = SemanticFlowGraph("method:root", "root", "start:root")
        g.nodes = {"A": unit("A", log=True), "R": unit("R", code="raise ValueError()", callee="<operator>.raise"),
                   "B": unit("B", log=True), "ret": unit("ret", kind=SemanticUnitKind.RETURN)}
        g.return_node_ids = {"ret"}
        for edge in [("start:root", "A"), ("A", "R"), ("R", "B"), ("B", "ret")]:
            g.add_edge(*edge)
        flow = EntrypointFlowResult("method:root", "root", "root", semantic_graphs={"root": g})
        fsm = LogFlowExtractor([LogTemplateWithMethod(c, "m", "method:m", c, [c], 1) for c in "AB"]).extract(flow)
        states = set(fsm.start_states)
        for symbol in "AB":
            states = {t.target for t in fsm.transitions if t.source in states and t.log_call_node_id == symbol}
        self.assertFalse(states & fsm.terminals)


if __name__ == "__main__":
    unittest.main()
