import unittest
from .ancestry import parents, resolve
from .field_edits import declarations
from .report import read


class Fields(unittest.TestCase):
    def test_explicit_and_ambiguous(self):
        names, imports = parents(b"""package a;
        import b.Parent;
        class Child<T> extends Parent<T> implements c.Store<T>, Closeable {}
        interface Plugin extends c.Store<Integer>, Listener {}
        """)
        self.assertEqual(names, ["Closeable", "Listener", "Parent", "c.Store"])
        catalog = {
            "Parent.java": ["src/a/Parent.java", "src/b/Parent.java"],
            "Store.java": ["src/c/Store.java", "src/d/Store.java"],
        }
        self.assertEqual(
            resolve("Parent", "src/a/X.java", imports, catalog), "src/b/Parent.java"
        )
        self.assertEqual(
            resolve("Parent", "src/a/X.java", [], catalog), "src/a/Parent.java"
        )
        self.assertEqual(
            resolve("c.Store", "src/a/X.java", [], catalog), "src/c/Store.java"
        )
        self.assertIsNone(resolve("Store", "src/a/X.java", [], catalog))
        self.assertIsNone(resolve("Store", "src/a/X.java", ["absent.Store"], catalog))

    def test_declaration_scope(self):
        src = b"""class Outer {
            transient String first, second;
            static /*transient*/ String shared;
            class Inner { String first; void run(){int first=0;} }
            interface Defaults { int value=1; }
        }"""
        items, errors = declarations(src)
        self.assertFalse(errors)
        self.assertEqual(
            [x[2:6] for x in items],
            [
                ("Outer", "first", "instance", 1),
                ("Outer", "second", "instance", 1),
                ("Outer", "shared", "static", 0),
                ("Outer.Inner", "first", "instance", 0),
                ("Outer.Defaults", "value", "static", 0),
            ],
        )
        self.assertEqual(items, declarations(src.replace(b"/*transient*/", b""))[0])
        self.assertNotEqual(
            items[0][-1],
            declarations(src.replace(b"transient String", b"String"))[0][0][-1],
        )

    def test_retention(self):
        rows = read("field-audit")
        self.assertEqual(len(rows), 584 * 3)
        table = {(r["issue"], r["mode"]): r for r in rows}
        self.assertEqual(len(table), len(rows))
        for r in rows:
            if r["mode"] != "union":
                continue
            before, after = [table[r["issue"], k] for k in ("initial", "extended")]
            self.assertEqual(int(r["omitted"]), 0)
            for k in "files bound roots methods computed_methods upstream_fields identity_fields".split():
                self.assertGreaterEqual(int(r[k]), max(int(before[k]), int(after[k])))
        summary = {(r["cohort"], r["mode"]): r for r in read("field-summary")}
        for c, n, a, b in [
            ("original", 271, 29, 31),
            ("strict", 60, 4, 4),
            ("external", 313, 20, 24),
        ]:
            self.assertEqual(int(summary[c, "union"]["n"]), n)
            self.assertEqual(int(summary[c, "initial"]["methods"]), a)
            self.assertEqual(int(summary[c, "union"]["methods"]), b)

    def test_transient(self):
        self.assertEqual(
            {r["issue"] for r in read("field-edits") if r["flipped"] == "1"},
            {"HUDI-1200", "WICKET-1701"},
        )
        flags = [r for r in read("field-witnesses") if r["flag"] == "1"]
        self.assertEqual(
            [(r["issue"], r["mode"], r["name"], r["category"]) for r in flags],
            [("HUDI-1200", "extended", "config", "direct")],
        )
        self.assertIn("CustomKeyGenerator.java@129", flags[0]["trace"])
        self.assertIn("SimpleKeyGenerator.java@35", flags[0]["trace"])

    def test_independent_inputs(self):
        rows = read("toolbar")
        self.assertEqual(len(rows), 36)
        for r in rows:
            prefix = r["mode"] == "prefix" or (
                r["mode"] == "toolbar" and r["revision"] == "parent"
            )
            self.assertEqual(r["child"], ("$toolbar$" if prefix else "") + r["index"])
            self.assertEqual(
                r["warning"] == "true", prefix and r["development"] == "true"
            )
        paths = {r["kind"]: r for r in read("toolbar-paths")}
        self.assertEqual(
            {k: int(v["edges"]) for k, v in paths.items()},
            {"read": 19, "literal": 19, "write": 21},
        )
        for r in paths.values():
            self.assertIn("Component.java@450", r["trace"])
            self.assertTrue(r["trace"].endswith("call/warn"))
