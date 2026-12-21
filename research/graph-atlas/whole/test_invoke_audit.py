"""Small compiler-only fixtures. No generated project classes or execution."""
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from invoke_audit import Audit, build, worker_for

SAMPLE = b"""
class Fixture {
  static int id(int x) { return x; }
  static int a=id(1);
  int b=id(2);
  static { id(3); }
  { id(4); }
  int m() { return id(5); }
  static int c=Math.abs(-4);
  int d=unknown(1);
  static java.util.function.IntSupplier deferred=()->id(6);
  static int nested=id(id(7));
  static Box b2=new Box(8);
}
class Box { Box(int x) {} }
interface Api {
  int constant = Fixture.id(0);
}
"""


class ContextTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            w=worker_for(build(Path(tmp)))
            try:
                cls.g=Audit(w,{"Fixture.java":SAMPLE},{},lambda _:True)
            finally:
                w.close()
        cls.sites=list(cls.g.sites.values())

    def test_expression_and_method_graph_are_distinct(self):
        self.assertEqual(self.g.cells[0,0,1],1)
        self.assertEqual(self.g.cells[0,0,0],9)
        self.assertEqual(self.g.stats["methodEdges"],1)
        self.assertEqual(sum(r["arguments"] for r in self.sites),9)
        self.assertEqual(sum(r["returns"] for r in self.sites),8)

    def test_contexts_before_attribution(self):
        self.assertEqual(Counter(r["context"] for r in self.sites),
                         {"static_field":6,"instance_field":1,"static_block":1,"instance_block":1})
        self.assertEqual(Counter(r["line"] for r in self.sites),
                         Counter([4,5,6,7,11,12,12,13,17]))
        self.assertEqual([r["line"] for r in self.sites if r["in_lambda"]],[11])

    def test_resolution_and_other_visits(self):
        self.assertEqual(self.g.cells[0,1,0],1)
        self.assertEqual(self.g.cells[0,2,0],1)
        self.assertGreater(self.g.stats["syntheticSites"],0)
        self.assertTrue(all(r["group"]=="explicit" for r in self.sites))
        self.assertEqual(self.g.counts[-1],0)

    def test_nested_calls_have_independent_tags(self):
        pair=[r for r in self.sites if r["line"]==12]
        self.assertEqual(len({r["site"] for r in pair}),2)
        self.assertTrue(all(r["arguments"]==r["returns"]==1 for r in pair))
