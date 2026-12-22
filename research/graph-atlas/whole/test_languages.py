"""Small syntax, isolation and integrity controls with artificial inputs."""
import io
import os
from pathlib import Path
import tempfile
import unittest

from whole.language_inventory import TEST, extension
from whole.language_syntax import analyze, check, generate, parser


class LanguageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR"))
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_go_member_and_tuple(self):
        raw = b"package demo\nfunc f(v int) { x:=v; x,v=v,x; obj.a=x; obj.b(v) }\n"
        base = analyze(raw, "go", self.root, direct=True)
        improved = analyze(raw, "go", self.root)
        self.assertEqual(base["writes"], 0)
        self.assertEqual(improved["writes"], 3)
        self.assertEqual(improved["calls"], 1)
        self.assertEqual(base["nodes"], improved["nodes"])
        self.assertEqual(improved, analyze(raw, "go", self.root))

    def test_receiver_is_not_destination(self):
        for lang, raw in (("python", b"r.x = f(r)\n"),
                          ("rust", b"fn g(){r.x = f(r);}"),
                          ("javascript", b"r.x = f(r);")):
            data = analyze(raw, lang, self.root)
            self.assertEqual(data["diagnostics"], 0)
            self.assertEqual(data["writes"], 1)
            self.assertGreaterEqual(data["reads"], 2)

    def test_endpoint_damage(self):
        raw = b"x = 1\n"
        root = parser("python").parse(raw).root_node
        buffer = io.BytesIO()
        generate(root, raw, buffer)
        records = buffer.getvalue().splitlines(keepends=True)
        self.assertTrue(records[-1].startswith(b"E "))
        with self.assertRaises(AssertionError):
            check(iter(records[:-1]), root, raw)
        records[1] = records[1].replace(b"N 2 1 ", b"N 2 0 ")
        with self.assertRaises(AssertionError):
            check(iter(records), root, raw)

    def test_partial(self):
        self.assertTrue(analyze(b"func broken(", "go", self.root)["diagnostics"])
        self.assertGreater(analyze(b"", "rust", self.root)["nodes"], 0)
        self.assertEqual(extension(b"x/Foo.MM"), ".mm")
        self.assertTrue(TEST.search(b"x/test/s.go"))
        self.assertTrue(TEST.search(b"a/f_test.go"))
        self.assertIsNone(TEST.search(b"library/latest/main.go"))

    def test_mixed_grammar(self):
        code = b"namespace Test { int apply() {return 1;} }"
        self.assertEqual(analyze(code, "cpp", self.root)["functions"], 1)
        self.assertGreater(analyze(code, "objc", self.root)["nodes"], 0)


if __name__ == "__main__":
    unittest.main()
