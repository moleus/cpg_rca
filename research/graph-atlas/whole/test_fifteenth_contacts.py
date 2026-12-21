import unittest

from fifteenth_contacts import (
    call_pairs, certificate, contact, distances, ownership, syntax_calls
)


def tree_with(n):
    return {i: (i-1, "operand" if i > 1 else "null", f"{i}@X.java:{i}/read/x".encode())
            for i in range(1, n+1)}


class TreeChecks(unittest.TestCase):
    def test_limit_inclusive(self):
        depth, roots = distances(tree_with(25), "values", 25, 25)
        self.assertEqual((roots, depth[25]), ({1}, 24))
        self.assertEqual(certificate(tree_with(25), 25, lambda _: {})["steps"], 24)
        with self.assertRaises(AssertionError):
            distances(tree_with(26), "values", 26, 26)

    def test_missing_and_cyclic(self):
        with self.assertRaises(AssertionError):
            distances(tree_with(2), "receiver", 3, 3)
        tree = tree_with(4)
        tree[2] = 4, "use", tree[2][2]
        with self.assertRaises(AssertionError):
            distances(tree, "receiver", 4, 4)
        del tree[2]
        with self.assertRaises(AssertionError):
            distances(tree, "receiver", 3, 4)

    def test_receiver_disabled(self):
        tree = tree_with(2)
        tree[2] = 1, "unresolvedReceiver", tree[2][2]
        with self.assertRaises(AssertionError):
            distances(tree, "values", 2, 2)
        self.assertEqual(distances(tree, "receiver", 2, 2)[0][2], 1)

    def test_ownership_does_not_pick_nested_method(self):
        spans = [(4, 12, 1), (6, 8, 2)]
        self.assertEqual(ownership(spans, 7), [1, 2])
        self.assertEqual(ownership(spans, 5), [1])
        self.assertEqual(ownership(spans, 13), [])

    def test_old_and_insertion_are_separate(self):
        self.assertEqual(contact(5, {5}, {6}), (1, 0))
        self.assertEqual(contact(6, {5}, {6}), (0, 1))
        self.assertEqual(contact(7, {5}, {6}), (0, 1))


class SiteChecks(unittest.TestCase):
    def test_syntax(self):
        text = b"class A { void f() {\n first.parse(\n arg);\n second.parse(b);\n}}"
        calls = syntax_calls(text)
        self.assertEqual(calls[2, "parse"], [(2, 3)])
        pts = [("A.java", 3, "read", "arg"), ("B.java", 1, "parameter", "x"),
               ("B.java", 1, "result", "parse"), ("A.java", 2, "call", "parse")]

        def result(edges):
            return call_pairs([1, 2, 3, 4], edges, pts, lambda _: calls)

        edges = ["argument", "use", "return"]
        self.assertEqual(result(edges)[0][2], "compatible")
        pts[-1] = ("A.java", 4, "call", "parse")
        self.assertEqual(result(edges)[0][2], "outside_arguments")
        pts[-1] = ("A.java", 5, "call", "parse")
        self.assertEqual(result(edges)[0][2], "unknown")
        pts[-1] = ("Other.java", 2, "call", "parse")
        self.assertEqual(result(edges)[0][2], "different_file")
        self.assertEqual(result(["argument", "store", "return"]), [])
        self.assertEqual(result(["argument", "load", "return"]), [])

    def test_bad_parse_is_unknown(self):
        self.assertFalse(syntax_calls(b"class Broken { f("))
