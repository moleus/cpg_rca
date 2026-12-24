"""python -m unittest test_scale, from this directory."""

import unittest

import features
import javafacts
import observe
import project
import slices
from snapshot import Snapshot, production

A = b"""package a;
import java.util.*;
public class Store extends Base {
  private Conf conf;
  static final Logger LOG = LoggerFactory.getLogger(Store.class);
  Store(Conf conf) { this.conf = conf; }
  String read(String key) {
    String path = conf.locate(key);
    if (path == null) {
      LOG.warn("No path for key {} in store", key);
      return null;
    }
    return open(path).trim();
  }
  private String open(String p) { throw new IllegalStateException("Cannot open " + p); }
  void later() { new Thread(new Runnable() { public void run() { read("x"); } }).start(); }
  class Inner { void go() { read("y"); } }
}
"""
B = b"""package a;
public class Conf {
  String root;
  String locate(String key) { return root + key; }
  void setRoot(String r) { root = r; }
}
"""
C = b"""package a;
class Base { void close() { } }
"""
TRACE = """Reading fails:
{noformat}
2014-01-02 10:00:00,123 WARN [main] a.Store: No path for key k7 in store
java.lang.IllegalStateException: Cannot open /tmp/k7
\tat a.Store.open(Store.java:15)
\tat a.Store.read(Store.java:14)
\tat java.lang.Thread.run(Thread.java:745)
Caused by: java.io.IOException: disk
\tat a.Conf.locate(Conf.java:4)
\t... 3 more
{noformat}
We should check the disk first."""


def snap():
    s = Snapshot([(p, javafacts.parse(x)) for p, x in (("src/main/java/a/Store.java", A), ("src/main/java/a/Conf.java", B), ("src/main/java/a/Base.java", C))])
    s.build()
    return s


def name(s, m):
    return s.type_facts(s.m_type[m])[0] + "." + s.m(m)[1]


class Scale(unittest.TestCase):
    def test_edges(self):
        s = snap()
        edges = {(name(s, a), name(s, b)) for a, b in zip(s.src, s.dst)}
        for e in (("Store.read", "Conf.locate"), ("Store.read", "Store.open"), ("Store$1.run", "Store.read"), ("Store.later", "Store$1.run"),
                  ("Store$Inner.go", "Store.read")):
            self.assertIn(e, edges)
        self.assertNotIn(("Store.open", "Store.read"), edges)
        root = s.field_ids[(s.type_id["a.Conf"], "root")]
        self.assertEqual([name(s, m) for m in s.writers[root]], ["Conf.setRoot"])

    def test_observation(self):
        o = observe.parse(TRACE)
        self.assertEqual([len(b["frames"]) for b in o["blocks"]], [3, 1])
        self.assertEqual([b["cause"] for b in o["blocks"]], [False, True])
        self.assertEqual((o["logs"][0]["cls"], o["logs"][0]["level"]), ("Store", 3))
        self.assertIn("check the disk", o["prose"])
        self.assertNotIn("Cannot open", o["prose"])

    def test_case(self):
        s = snap()
        blobs = {"A": A, "B": B, "C": C}
        c = features.Case(s, list("ABC"), features.FileCache(), observe.parse(TRACE), "store", blobs.get)
        frames = c.frames()
        self.assertEqual([(name(s, f[3]), f[4]) for f in frames], [("Store.open", 15), ("Store.read", 13), ("Conf.locate", 4)])
        em = c.emitters()
        self.assertEqual([name(s, m) for m in em], ["Store.read"])
        c.matrices()
        d = c.dependencies(frames, em)
        self.assertEqual({name(s, m) for m in d["data"]}, {"Conf.locate"})
        self.assertIn("Conf.setRoot", {name(s, m) for m in d["data_field"]})

    def test_failing_test_reaches_production_code(self):
        t = b"""package a;
public class TestStore {
  @Test public void testRead() {
    Conf c = new Conf();
    assertNotNull(c.locate("k"));
  }
}
"""
        trace = """java.lang.AssertionError: null
	at org.junit.Assert.fail(Assert.java:86)
	at a.TestStore.testRead(TestStore.java:5)"""
        o = observe.parse(trace)
        others = {"TestStore.java": [("src/test/java/a/TestStore.java", "T")]}
        self.assertEqual(project.test_sources(o, others), {"src/test/java/a/TestStore.java": "T"})
        s = Snapshot([("src/main/java/a/Conf.java", javafacts.parse(B)), ("src/test/java/a/TestStore.java", javafacts.parse(t))])
        s.build()
        c = features.Case(s, list("BT"), features.FileCache(), o, "", {"B": B, "T": t}.get)
        frames = c.frames()
        c.matrices()
        d = c.dependencies(frames, c.emitters())
        self.assertIn("Conf.locate", {name(s, m) for m in d["line"]})
        self.assertFalse(c.body[frames[0][3]])

    def test_slice_guard(self):
        root = slices.tree(A)
        m = slices.find_method(root, 7, 14)
        out, params = slices.slice_at(m, 13)
        self.assertIn(("call", "locate", 8, 1), out["data"])
        self.assertEqual(params, {0})

    def test_execution_order(self):
        src = b"""class X { void f(int a) {
  first();
  if (a > check()) {
    inside();
    crash();
    after();
  } else {
    opposite();
  }
  for (int i = 0; i < a; i++) { looped(); }
  try { tried(); } catch (E e) {
    handler();
  }
  last();
} }"""
        m = slices.find_method(slices.tree(src), 1, 15)
        at = lambda line: {k: sorted(n for n, _ in v) for k, v in slices.execution_order(m, line).items()}
        x = at(5)
        self.assertEqual(x["sure"], ["check", "crash", "first", "inside"])
        self.assertEqual(x["never"], ["opposite"])
        self.assertEqual(x["later"], ["after", "handler", "last", "looped", "tried"])
        x = at(12)
        self.assertIn("tried", x["maybe"])
        self.assertIn("inside", x["maybe"])
        self.assertIn("first", x["sure"])

    def test_paths(self):
        self.assertTrue(production("core/src/main/java/a/Store.java"))
        for p in ("core/src/test/java/a/Store.java", "a/TestStore.java", "a/StoreTest.java", "x/gen/thrift/gen-javabean/A.java"):
            self.assertFalse(production(p))

    def test_comment_only_change(self):
        self.assertTrue(project.COMMENT.match("   * text"))
        self.assertTrue(project.COMMENT.match("  // text"))
        self.assertFalse(project.COMMENT.match("  a = b * c; // text"))


if __name__ == "__main__":
    unittest.main()
