"""Small original graph controls. Use the pinned base on PYTHONPATH."""
import unittest

import networkx as nx

from projection import collect, project
from score import Site, chain_order, draw


def graph_fixture():
    g = nx.MultiDiGraph()

    def node(key, label, **attrs):
        g.add_node(key, label=f'"{label}"', **{k: f'"{v}"' for k, v in attrs.items()})

    def edge(a, b, label):
        g.add_edge(a, b, label=f'"{label}"')

    for method, owner in [("root", "Top"), ("base", "Base"), ("one", "First"), ("two", "Second")]:
        node(method, "METHOD", NAME="go", FULL_NAME=owner + ".go:int()", IS_EXTERNAL="false")
    node("modifier", "MODIFIER", MODIFIER_TYPE="ABSTRACT")
    edge("base", "modifier", "AST")
    node("site", "CALL", NAME="go", METHOD_FULL_NAME="Base.go:int()",
         DISPATCH_TYPE="DYNAMIC_DISPATCH", SIGNATURE="int()")
    edge("root", "site", "CONTAINS")
    for dest in ["root", "base", "two", "one", "two"]:
        edge("site", dest, "CALL")
    node("super", "TYPE", TYPE_DECL_FULL_NAME="Base")
    node("sub", "TYPE_DECL", FULL_NAME="Second")
    edge("sub", "super", "INHERITS_FROM")
    node("table", "BINDING", NAME="go", METHOD_FULL_NAME="Second.go:int()", SIGNATURE="int()")
    edge("sub", "table", "BINDS")
    return g


def pick(g, policy, budget=2):
    rows, names, _ = collect(g)
    return project(rows, names, policy, budget)["site"]


class ProjectionTests(unittest.TestCase):
    def test_prefer_declaration(self):
        g = graph_fixture()
        self.assertEqual(pick(g, "lookup"), ("base",))
        self.assertEqual(pick(g, "direct"), ("base", "one"))

    def test_drop_self_abstract_duplicates(self):
        g = graph_fixture()
        self.assertEqual(pick(g, "concrete", None), ("one", "two"))
        self.assertEqual(pick(g, "union", 1), ("one",))
        self.assertEqual(pick(g, "union", None), ("one", "two"))

    def test_no_padding_from_field(self):
        g = graph_fixture()
        for edge in list(g.out_edges("site", keys=True)):
            g.remove_edge(*edge)
        self.assertEqual(pick(g, "direct"), ())
        self.assertEqual(pick(g, "lookup"), ("base",))
        self.assertEqual(pick(g, "union"), ("two",))

    def test_binding_requires_signature(self):
        g = graph_fixture()
        self.assertEqual(pick(g, "binding"), ("two",))
        g.nodes["table"]["SIGNATURE"] = '"int(int)"'
        self.assertEqual(pick(g, "binding"), ())

    def test_binding_requires_dynamic_dispatch(self):
        g = graph_fixture()
        g.nodes["site"]["DISPATCH_TYPE"] = '"STATIC_DISPATCH"'
        self.assertEqual(pick(g, "binding"), ())

    def test_collision_never_substitutes_another_id_for_native_edge(self):
        g = graph_fixture()
        g.add_node("collision", **dict(g.nodes["two"]))
        self.assertEqual(pick(g, "concrete"), ("one",))
        self.assertEqual(pick(g, "binding"), ())

    def test_receiver_chain_and_ambiguous_siblings(self):
        chain = nx.DiGraph([("outer", "inner"), ("other", "inner")])
        self.assertEqual(chain_order(chain, ["outer", "inner"]), ["inner", "outer"])
        self.assertEqual(chain_order(chain, ["outer", "other"]), [])

    def test_sampling_invariant_to_walk_order(self):
        sites = [Site("", f"Source.java:1:{n}", "", "", "", "", "", "") for n in range(10)]
        self.assertEqual(draw(sites, 4), draw(list(reversed(sites)), 4))
        with self.assertRaises(AssertionError):
            draw(sites + sites)


if __name__ == "__main__":
    unittest.main()
