import tempfile, unittest
from pathlib import Path
from .variables import build, effects
from .receiver_graph import augment, resolved, augmented
from .report import by_key, read


class ReceiverTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        base = Path(temp.name)
        (base / "Buffer.java").write_text("""
import java.nio.ByteBuffer;
class Buffer {
  static final int first=4,second=5;
  ByteBuffer data,other;
  void write(){data.put(first,(byte)1);}
  int read(){return data.get(first);}
  int different(){return data.get(second);}
  int otherBuffer(){return other.get(first);}
  int size(){return data.capacity();}
  void change(){}
  static void fixed(){}
  int after(Buffer item){
    item.fixed();
    item.change();
    return item.size();
  }
  int replaced(Buffer item, Buffer next){
    item.change();
    item=next;
    return item.size();
  }
}
""")
        cls.raw = build(base, base / "classes")
        cls.g = augment(build(base, base / "classes", True))
        assert not cls.raw.errors and not cls.g.errors

    def node(self, method, kind, name):
        return self.g.locate(method=method, kind=kind, name=name)

    def test_explicit(self):
        src = self.node("size", "read", "data")
        dest = self.node("size", "call", "capacity")
        self.assertNotIn(dest, self.g.search([src], effects))
        self.assertIn(dest, self.g.search([src], resolved))
        fixed = self.node("after", "call", "fixed")
        self.assertFalse(any("receiver" in r.lower() for j, r in self.g.back[fixed]))
        self.assertEqual(self.raw.nodes, self.g.nodes)
        self.assertEqual(
            self.raw.edges, [e for e in self.g.edges if e.relation in effects]
        )

    def test_offset(self):
        src = self.node("write", "call", "put")
        dest = self.node("read", "call", "get")
        self.assertNotIn(dest, self.g.search([src], resolved))
        self.assertIn(dest, self.g.search([src], augmented))
        for name in ("different", "otherBuffer"):
            self.assertNotIn(
                self.node(name, "call", "get"), self.g.search([src], augmented)
            )

    def test_overwrite(self):
        for method in ("after", "replaced"):
            a = self.node(method, "call", "change")
            b = self.node(method, "call", "size")
            self.assertEqual(b in self.g.search([a], augmented), method == "after")

    def test_page(self):
        rows = read("page")
        self.assertEqual(len(rows), 90)
        for r in rows:
            expected = int(r["delta"]) > 0 and (
                r["mode"] == "clear"
                or (r["mode"] == "natural" and r["revision"] == "parent")
            )
            self.assertEqual(r["result"] == "ArrayIndexOutOfBoundsException", expected)
            self.assertEqual(int(r["byte"]) & 1, 1)
        paths = read("page-paths")
        self.assertEqual([r["edges"] for r in paths], ["", "", "4", "", "4", "17"])
        for t in ("cell", "mutation", "unresolvedReceiver", "receiver"):
            self.assertIn("-" + t + "->", paths[-1]["trace"])

    def test_eighth(self):
        new = by_key("eighth-pairs")
        self.assertEqual(len(new), 200)
        prior = {r["repo"] for r in read("through-seven")}
        self.assertFalse(prior & {r["repo"] for r in new.values()})
        overlap = by_key("eighth-overlap")
        self.assertEqual(
            {k for k in new if any(overlap[k][x] for x in ("raw", "words", "source"))},
            {"SQOOP-599", "MAHOUT-347"},
        )
        for r in read("eighth-lineage"):
            if r["dataset"] == "eighth":
                self.assertTrue(
                    all(
                        not int(r[x] or 0)
                        for x in ("keys", "projects", "revisions", "digests")
                    )
                )
