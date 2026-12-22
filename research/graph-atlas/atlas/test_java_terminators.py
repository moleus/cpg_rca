import unittest

from .edit_owners import file_labels
from .java_terminators import install, java_lines, normalized_diff


class LinePositions(unittest.TestCase):
    def test_java_terminators(self):
        source = b"a\r\nb\rc\n\rd\r\r\ne\x0b\f\r"
        value = java_lines(source)
        self.assertEqual(value, b"a\r\nb\nc\n\nd\n\r\ne\x0b\f\n")
        self.assertEqual(len(source), len(value))
        self.assertEqual(value, java_lines(value))

    def test_unknown_project(self):
        class Reader:
            def get(self, oid):
                return b"x\r" + oid

        install(Reader)
        self.assertEqual(Reader().get(b"y"), b"x\ny")

    def test_ownership(self):
        rows = [b"class A {", b"void a() {}", b"void b() {", b"f();", b"}", b"}"]
        before = b"\r".join(rows)
        after = before.replace(b"f();", b"g();")
        patch = normalized_diff(before, after)
        self.assertIn("@@ -4 +4 @@", patch)
        self.assertEqual(file_labels("twentieth", {"a": (2, 2), "b": (3, 5)}, patch), ({"b"}, set()))
        self.assertEqual(normalized_diff(before, b"\n".join(rows)), "")
        self.assertIsNone(normalized_diff(b"x\r\n", b"y\n"))

    def test_gap(self):
        patch = normalized_diff(b"a\rb\rc", b"a\rb\rx\rc")
        self.assertIn("@@ -2,0 +3 @@", patch)
        self.assertEqual(file_labels("twentieth", {"a": (1, 1), "b": (2, 3)}, patch), ({"b"}, set()))
