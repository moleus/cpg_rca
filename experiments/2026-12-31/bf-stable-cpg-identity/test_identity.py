"""Small offline unit tests. report.py checks the real exports separately."""
from collections import Counter
import json
from types import SimpleNamespace
import unittest

from identity import Graph, edge_overlap, edge_tuple, match, unique_join, vertex_props
from inputs import FIX, layout, sources, variant
from report import diff_bytes
from validation import score


def node(i, kind, **properties):
    return {"id": {"@value": i}, "label": kind, "properties":
            {k: {"@value": {"@value": [v]}} for k, v in properties.items()}}


def edge(i, j, serial=0, val="x"):
    return {"id": serial, "outV": i, "inV": j, "label": "AST",
            "properties": {"a": {"@type": "g:Property", "@value": val, "id": serial}}}


def toy(offset=0, issue=None):
    f, t, m, c = range(offset, offset+4)
    vertices = [node(f, "FILE", NAME="X.java"), node(t, "TYPE_DECL", FULL_NAME="X"),
                node(m, "METHOD", FULL_NAME="X.f:void()", SIGNATURE="void()"),
                node(c, "CALL", ORDER=1, CODE="f()", TYPE_FULL_NAME="void")]
    edges = [edge(f, t), edge(t, m), edge(m, c)]
    if issue == "collision":
        vertices.append(node(c+1, "METHOD", FULL_NAME="X.f:void()", SIGNATURE="void()"))
        edges.append(edge(t, c+1))
    if issue == "multi":
        edges.append(edge(t, c))
    if issue == "cycle":
        edges.append(edge(c, f))
    if issue == "type":
        vertices[-1] = node(c, "CALL", ORDER=1, CODE="f()", TYPE_FULL_NAME="int")
    blob = json.dumps({"@value": {"vertices": vertices, "edges": edges}})
    return Graph(blob, {"X.java": b"class X {}"}, {"X.java": "X.java"})


class IdentityTest(unittest.TestCase):
    def test_numeric_id_is_local(self):
        a, b = toy(), toy(60)
        mapping, _, _ = match(a, b)
        self.assertEqual(mapping, {i: i+60 for i in range(4)})
        self.assertEqual(edge_overlap(a, b, mapping), 3)

    def test_collision_vetoes_descendants(self):
        a, b = toy(), toy(60, "collision")
        m, _, stat = match(a, b)
        self.assertEqual(stat["collision_keys"], 1)
        self.assertEqual(m, {0: 60, 1: 61})
        self.assertEqual(match(b, a)[0], {60: 0, 61: 1})

    def test_ambiguous_ast_and_type(self):
        for issue in ["multi", "cycle", "type"]:
            self.assertNotIn(3, match(toy(), toy(0, issue))[0])

    def test_uniqueness_both_directions(self):
        m, s = unique_join({1: "k", 2: "k", 3: "u", 4: "q"}, {9: "k", 8: "u", 7: "u", 6: "q"})
        self.assertEqual(m, {4: 6})
        self.assertEqual(s["collision_keys"], 2)

    def test_typed_edges_with_parallel_copies(self):
        a = SimpleNamespace(edges=Counter([edge_tuple(edge(0, 1))]*3))
        b = SimpleNamespace(edges=Counter([edge_tuple(edge(6, 9, 2)), edge_tuple(edge(6, 9, 3)),
                                           edge_tuple(edge(9, 6)), edge_tuple(edge(6, 9, 4, "y"))]))
        self.assertEqual(edge_overlap(a, b, {0: 6, 1: 9}), 2)
        with self.assertRaises(ValueError):
            edge_overlap(a, b, {0: 6, 1: 6})

    def test_exact_filename_only(self):
        v = node(1, "LOCAL", CLOSURE_BINDING_ID="a/X.java:z", CODE="a/X.java:z")
        aliases = {"a/X.java": "X.java"}
        self.assertEqual(vertex_props(v, aliases), {"CLOSURE_BINDING_ID": "X.java:z",
                                                     "CODE": "a/X.java:z"})
        self.assertEqual(vertex_props(v, aliases, False)["CLOSURE_BINDING_ID"], "a/X.java:z")

    def test_label_blind_edit_truth(self):
        data = sources("fixture", None)
        self.assertTrue(all(b"// @" not in f for f in data.values()))
        swap, origin = variant(data, "swap")
        self.assertEqual([origin[FIX][i] for i in [8, 14, 19]], [11, 15, 22])
        self.assertEqual(data[FIX].splitlines()[12:], swap[FIX].splitlines()[12:])
        _, ins = variant(data, "insert")
        self.assertIsNone(ins[FIX][14])
        self.assertEqual(ins[FIX][15], 14)
        self.assertEqual(list(layout(data, "rank").values()), sorted(data, reverse=True))

    def test_count_false_and_unknown_separately(self):
        self.assertEqual(score({1: 3, 2: 4}, {1: 3, 2: 5, 6: 4}),
                         {"correct": 1, "false": 1, "abstain": 1})
        self.assertEqual(diff_bytes(b"a"*65536 + b"ab", b"a"*65536 + b"bcde"), 4)


if __name__ == "__main__":
    unittest.main()
