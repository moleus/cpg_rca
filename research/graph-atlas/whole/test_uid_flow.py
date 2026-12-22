"""Cross-check the pinned slice using only its public identifiers and tables."""
from pathlib import Path
import unittest

from whole.native_check import read
from whole.uid_flow import HIGH, MODES, definition, lookup, normalized
from whole.uid_graph import PATHS

OUTPUT = Path("whole/results/uid-flow")


def connected(edges, mode, start, end):
    seen = {start}
    while True:
        before = len(seen)
        seen.update(r["dst"] for r in edges if r["src"] in seen and r["mode"] in ("syntax", mode))
        if before == len(seen):
            return end in seen


class SliceTest(unittest.TestCase):
    def groups(self):
        for w in read(PATHS):
            def pick(name):
                return [r for r in read(OUTPUT / (name+".csv")) if
                        (r["function"], r["version"]) == (w["function"], w["version"])]
            yield w, pick("bindings"), pick("flow")

    def test_isolated_bindings(self):
        self.assertEqual(len(read(PATHS)), 4)
        for w, native, edges in self.groups():
            refs = [t for t in native if t["name"] == HIGH]
            decl = lookup(refs, kind="init")["dst"]
            self.assertTrue(all(decl == (t["src"] if t["role"] == "reads" else t["dst"]) for t in refs))
            ids = {x["occurrence"] for x in native}
            for r in edges:
                self.assertTrue(r["id"].startswith(w["version"]+":"+w["function"]+":"))
                for end in ("src", "dst"):
                    if r[end].startswith("6902."):
                        self.assertIn(r[end], ids)
                self.assertEqual(r["native_edge"], "absent")

    def test_guard_and_fallback(self):
        for w, native, edges in self.groups():
            ret = "return@" + w["return"]
            def flows(src, mode):
                return connected(edges, mode, src, ret)
            self.assertTrue(flows("prior:"+HIGH, "bypass"))
            for mode in MODES:
                self.assertEqual(flows("out:monNodeId", mode), mode == "success")
                expected = mode == "success" or (mode == "failure" and w["failure_thread"] == "0")
                self.assertEqual(flows("out:lnxOsTid", mode), expected)
                if mode != "bypass":
                    self.assertFalse(flows("prior:"+HIGH, mode))
            node = lookup(native, line=w["failure_node"], kind="write", name="monNodeId")
            self.assertTrue(flows(node["occurrence"], "failure"))
            self.assertFalse(flows(node["occurrence"], "success"))
            self.assertEqual(sum(r["relation"] == "may_write" for r in edges), 6)

    def test_store_join(self):
        for w, native, edges in self.groups():
            if w["function"].endswith("Fast"):
                continue
            a, b, use = w["store"].split()
            defs = {lookup(native, line=i, kind="write")["occurrence"] for i in [a, b]}
            for mode in MODES:
                self.assertEqual(defs, {r["src"] for r in edges if r["mode"] == mode and
                                       r["relation"] == "reaches" and r["line"] == use})

    def test_reassignment_and_offsets(self):
        state = {}
        definition(state, "x", ["a"])
        definition(state, "x", ["b"], weak=True)
        self.assertEqual(state["x"], {"a", "b"})
        definition(state, "x", ["c"])
        self.assertEqual(state["x"], {"c"})
        text = b"static THREAD_P int value; static THREAD_POOL int y;"
        self.assertEqual(len(normalized(text)), len(text))
        self.assertEqual(normalized(text).count(b"THREAD_POOL"), 1)
