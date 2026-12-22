import unittest

from whole import native_graph as graph
from whole.native22 import candidates, declarations, escape


class BoundaryTests(unittest.TestCase):
    def test_names(self):
        raw = b"""package a.b_c; class D { class E { native void some_method(int x); }
                void h() { String s = "native void notReal();"; }
                native void over(); native void over(byte x); }"""
        error, keys = declarations(raw)
        self.assertFalse(error)
        self.assertEqual([k for _, _, k in keys],
                         ["Java_a_b_1c_D_00024E_some_1method", "Java_a_b_1c_D_over", "Java_a_b_1c_D_over"])
        self.assertEqual(escape("A_1\u03b2"), "A_11_003b2")
        self.assertEqual(escape("\U0001F600"), "_0d83d_0de00")
        self.assertEqual(declarations(b"class A {void g(){class B {native int f();}}}")[1][0][2], "")

    def test_candidate_states(self):
        names = [(2, i, i+1, k) for i, k in enumerate(("Java_A_g", "Java_A_x", "Java_A_x", "Java_A_e", ""))]
        short = [1, 0, 3, 5]
        table = {"Java_A_g": [short], "Java_A_x": [short], "Java_A_x__I": [[1, 1, 7, 9]]}
        rows = list(candidates(names, table))
        self.assertEqual([r[4] for r in rows], ["one_short", "ambiguous", "ambiguous", "missing", "unsupported"])
        table["Java_A_g"].append([3, 0, 4, 6])
        self.assertEqual(next(candidates(names, table))[4], "ambiguous")

    def test_function_and_declaration(self):
        src = b"int Java_A_go(int x) { return x; } int Java_A_stop();"
        nodes = graph.analyze(src, "cpp")
        self.assertEqual([r[6] for r in nodes if r[0] == "function"], ["Java_A_go"])
        self.assertTrue(any(r[0] == "prototype" and r[6] == "Java_A_stop" for r in nodes))
        self.assertEqual(declarations(b"class A {native int go(int x);}")[1][0][2], "Java_A_go")
