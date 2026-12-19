import subprocess
import tempfile
import unittest
from pathlib import Path

from .receiver_graph import augment, augmented
from .report import by_key, hit, read
from .variables import build
from .virtual import enrich, extended, virtual


class Dispatch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        base = Path(temp.name)
        (base / "Example.java").write_text("""
import java.util.*;
interface Factory { Map<String,Integer> create(); }
interface Selected extends Factory {}
class Wrong implements Factory {
    public Map<String,Integer> create() { return Collections.emptyMap(); }
}
class Right implements Selected {
    String key() { return "I"; }
    public Map<String,Integer> create() {
        Map<String,Integer> data = new HashMap<>();
        data.put(key(), 3);
        return data;
    }
    int consume(Selected f) {
        Map<String,Integer> data = f.create();
        return data.get("i");
    }
    int replaced(Map<String,Integer> data, Map<String,Integer> next) {
        data.put("I", 3);
        data = next;
        return data.get("I");
    }
    int other(Map<String,Integer> data, Map<String,Integer> next) {
        data.put("I", 3);
        return next.get("I");
    }
}""")
        out = base / "classes"
        cls.graph = augment(build(base, out, True))
        subprocess.run(
            ["javac", "-proc:none", "-d", out, "runtime/VirtualEdges.java"], check=True
        )
        subprocess.run(["java", "-cp", out, "VirtualEdges", base], check=True)
        cls.stats = enrich(cls.graph, base)

    def test_return_and_container(self):
        g = self.graph
        self.assertEqual(g.errors, 0)
        self.assertEqual(self.stats["dispatch"], 1)
        self.assertEqual(self.stats["unmapped"], 0)
        sink = g.locate(method="consume", kind="call", name="get")
        src = g.locate(method="create", kind="call", name="key")
        obj = g.locate(method="create", kind="local", name="data")
        self.assertNotIn(sink, g.search([obj], augmented))
        self.assertIn(sink, g.search([obj], virtual))
        self.assertNotIn(sink, g.search([src], virtual))
        path = g.search([src], extended)[sink]
        edges = [relation for _, relation in path]
        self.assertIn("container", edges)
        self.assertIn("dispatch", edges)
        self.assertIn("receiver", edges)

    def test_distinct_and_overwritten_receivers(self):
        g = self.graph
        for method in ("other", "replaced"):
            src = g.locate(method=method, kind="call", name="put")
            sink = g.locate(method=method, kind="call", name="get")
            self.assertNotIn(sink, g.search([src], extended))


class Ledger(unittest.TestCase):
    def test_bounds(self):
        replay = by_key("receivers-development")
        audit = by_key("virtual-past")
        prior = by_key("through-seven")
        self.assertEqual(audit.keys(), replay.keys())
        self.assertEqual(audit.keys(), prior.keys())
        pool = {k for k, r in replay.items() if int(r["upstream"])}
        self.assertEqual(pool, {k for k, r in audit.items() if int(r["eligible"])})
        before = {k for k, r in prior.items() if int(r["retrieved"])}
        self.assertTrue(before <= pool)
        self.assertEqual((len(pool), len(pool - before)), (281, 14))
        winners = {k for k, r in replay.items() if hit(r, "upstream")}
        self.assertEqual(len(winners), 89)
        last = set()
        for mode, targets, lost, bound in [
            ("ancestor", 24, 77, 101),
            ("receiver", 31, 74, 105),
            ("dispatch", 31, 74, 105),
            ("collections", 31, 74, 105),
            ("frame_calls", 44, 72, 116),
            ("all_calls", 47, 69, 116),
        ]:
            reached = {k for k, r in audit.items() if int(r[mode + "_eligible"])}
            self.assertTrue(last <= reached <= pool)
            self.assertEqual(len(reached), targets)
            self.assertEqual(len(winners - reached), lost)
            self.assertEqual(len(winners | reached), bound)
            last = reached

    def test_column_controls(self):
        rows = read("columns")
        self.assertEqual(len(rows), 48)
        for r in rows:
            native = r["mode"] in ("table", "query")
            checking = (native and r["revision"] == "fix") or r["mode"] == "checking"
            self.assertEqual(r["producer_released"] == "true", native)
            self.assertEqual(
                r["result"],
                "ok" if r["metadata"] == r["requested"]
                else "IllegalArgumentException" if checking else "NullPointerException",
            )
        trace = next(r for r in read("column-paths")
                     if r["mode"] == "collections" and r["source"] == "getColumnName")
        self.assertEqual(int(trace["edges"]), 13)
        for kind in ("container", "dispatch", "receiver"):
            self.assertIn("-" + kind + "->", trace["trace"])
