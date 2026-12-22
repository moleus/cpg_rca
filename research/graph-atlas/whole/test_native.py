import io
from pathlib import Path
import tempfile
import unittest
import zlib

from whole.native_check import verify_stream
from whole.native_graph import build, syntax
from whole.native_sources import cache, language, oid, sha
from whole.native_syntax import analyze


class NativeTest(unittest.TestCase):
    def fixture(self, sources):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            blobs = root / "blobs"
            blobs.mkdir()
            files = {}
            for fid, (name, data) in enumerate(sources.items(), 1):
                cache(blobs, oid(data), data)
                files[name] = (fid, oid(data), language(name))
            row = dict(issue="test", repo="lab", parent="0"*40, file_graph="1"*64, native=len(files))
            out = io.BytesIO()
            result = build(row, files, root, out)
            self.assertEqual(sha(out.getvalue()), result["graph_sha256"])
            self.assertEqual(result, build(row, files, root))
            ids = set()
            ends = set()
            for line in out.getvalue().splitlines()[1:]:
                fields = line.split(b"\t")
                if fields[0] == b"E":
                    ends.update(fields[2:4])
                else:
                    node = (b"F" if fields[0] == b"F" else b"") + fields[1]
                    self.assertNotIn(node, ids)
                    ids.add(node)
            self.assertFalse(ends - ids)
            total, _ = verify_stream(result, io.BytesIO(out.getvalue()), {})
            self.assertEqual(total, len(ids))
            return result, out.getvalue()

    def test_scopes_and_directions(self):
        r, data = self.fixture({b"x.c": b"static int v; int f(int x){int i=x; i++; v=i; return v;}"})
        self.assertEqual([r[k] for k in ("global", "static", "function", "parameter", "local")], [1]*5)
        self.assertEqual([r[k] for k in ("reads", "writes", "init")], [4, 3, 1])
        self.assertEqual((r["update_lexical"], r["read_lexical"], r["write_unique"]), (1, 2, 1))
        self.assertIn(b"E\treads\t", data)
        self.assertIn(b"E\twrites\t", data)

    def test_members_and_overloads(self):
        r, _ = self.fixture({
            b"c.hpp": b"class C { static int x; int m(){int x=0; this->x=x; return f()+g()+h();} };",
            b"a.cpp": b"int f(){} int g(){}",
            b"b.cpp": b"int f(int a){}",
        })
        self.assertEqual([r[k] for k in ("class", "field", "static", "write_unique")], [1]*4)
        self.assertEqual([r["call_" + k] for k in ("unique", "ambiguous", "unknown")], [1]*3)
        self.assertEqual(r["candidate"], 2)

    def test_shadow(self):
        r, data = self.fixture({b"s.cpp": b"int f(int x){ { int x; x=1; } return x; }"})
        self.assertEqual(r["write_lexical"], 1)
        self.assertEqual(r["read_lexical"], 1)
        lines = [line.split(b"\t") for line in data.splitlines()]
        ids = {x[2]: x[1] for x in lines if x[0] == b"N"}
        self.assertIn([b"E", b"writes", ids[b"write"], ids[b"local"], b"lexical"], lines)
        self.assertIn([b"E", b"reads", ids[b"parameter"], ids[b"read"], b"lexical"], lines)

    def test_unresolved_and_duplicates(self):
        r, _ = self.fixture({b"a.cc": b"int f(){return 0;}", b"b.cc": b"int f(){return 0;}",
                             b"a.go": b"", b"c.cpp": b"int main(){ f(); (*p)(); a[i]=0; }"})
        self.assertEqual((r["verified"], r["unsupported"], r["parsed"]), (4, 1, 3))
        self.assertEqual((r["call_ambiguous"], r["indirect_call"], r["indirect_write"]), (1, 1, 1))

    def test_diagnostics_and_content(self):
        r, _ = self.fixture({b"bad.c": b"void f(int x {", b"empty.c": b""})
        self.assertEqual((r["diagnostic_files"], r["parsed"]), (1, 2))
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            with self.assertRaises(ValueError):
                cache(folder, "0"*40, b"example")
            (folder / "blobs").mkdir()
            (folder / "blobs" / oid(b"a")).write_bytes(zlib.compress(b"b"))
            with self.assertRaises(AssertionError):
                syntax(folder, oid(b"a"), "c")

    def test_declarators(self):
        nodes = analyze(b"int (*fp)(int); int g(int); void z(){int a=0,b=2; a+=b;}", "c")
        self.assertEqual([r[6] for r in nodes if r[0] == "prototype"], ["g"])
        self.assertEqual([r[6] for r in nodes if r[0] == "global"], ["fp"])
        self.assertEqual([r[6] for r in nodes if r[0] == "init"], ["a", "b"])


if __name__ == "__main__":
    unittest.main()
