import tempfile, unittest
from collections import Counter
from pathlib import Path
from .variables import build, effects, computations, identity
from .report import read


class Variables(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        base = Path(temp.name)
        (base / "State.java").write_text("""
class State {
    static int global;
    int x;
    State(int x){ this.x = x; }
    void shadow(int x) { x = 1; }
    int read() { return x; }
    void first(){ int lost=42; lost=0; check(lost); }
    void second(){ int lost=10; check(lost); }
    void check(int y){ if (y < 0) throw new IllegalStateException(); }
    int choose(boolean flag){ int v=5; if(flag) v=6; else v=7; return v; }
    int partial(boolean flag){ int v=5; if(flag) v=6; return v; }
    void unrelated(){ int lost=4; }
    int select(int[] a, int idx){ return a[idx]; }
    void delayed(int y){ Runnable r=() -> { int k=y; }; }
}""")
        (base / "Peer.java").write_text("""
class Peer {
    static int global;
    static void publish(int v) { State.global = v; }
    static int consume(){ return State.global; }
    static int own(){ return global; }
    int sum(State s){ return s.read() + 1; }
    int separate(){ State a=new State(1), b=new State(2); a.x=8; return b.x; }
}""")
        cls.g = build(base, base / "classes")
        assert cls.g.errors == 0

    def loc(self, m, k, n):
        return self.g.locate(method=m, kind=k, name=n)

    def test_static_cross_file(self):
        src = self.loc("publish", "parameter", "v")
        dst = self.loc("consume", "read", "global")
        path = self.g.search([src])
        self.assertIn(dst, path)
        self.assertNotIn(self.loc("own", "read", "global"), path)
        self.assertEqual([r for i, r in path[dst]], ["use", "assign", "store", "load"])
        self.assertEqual(self.g.nodes[self.g.nodes[dst].declaration].file, "State.java")
        self.assertEqual(self.g.nodes[self.g.nodes[dst].declaration].kind, "static")

    def test_this_and_parameter(self):
        src = self.loc("<init>", "parameter", "x")
        end = self.loc("sum", "call", "read")
        self.assertIn(end, self.g.search([src]))
        self.assertNotIn(end, self.g.search([self.loc("shadow", "write", "x")]))
        self.assertNotIn(self.loc("sum", "op", "PLUS"), self.g.search([src]))
        self.assertIn(self.loc("sum", "op", "PLUS"), self.g.search([src], computations))

    def test_control_and_overwrite(self):
        end = self.loc("check", "throw", "throw")
        start = self.loc("first", "write", "lost")
        self.assertNotIn(end, self.g.search([start], computations))
        path = self.g.search([start], effects)[end]
        self.assertEqual(path[-1][1], "control")
        for m in ("first", "unrelated"):
            self.assertNotIn(
                end, self.g.search([self.loc(m, "local", "lost")], effects)
            )
        self.assertIn(
            end, self.g.search([self.loc("second", "local", "lost")], effects)
        )
        self.assertEqual(self.g.search([end], effects, True)[start][-1][0], path[0][0])

    def test_if_join(self):
        for m in ("choose", "partial"):
            deps = self.g.search([self.loc(m, "read", "v")], identity, True)
            self.assertEqual(self.loc(m, "local", "v") in deps, m == "partial")
            self.assertEqual(
                sum(self.g.nodes[i].kind == "write" for i in deps),
                2 if m == "choose" else 1,
            )

    def test_index_is_not_element(self):
        i = self.loc("select", "read", "idx")
        self.assertNotIn(self.loc("select", "op", "ARRAY_ACCESS"), self.g.search([i]))
        self.assertIn(
            self.loc("select", "op", "ARRAY_ACCESS"), self.g.search([i], computations)
        )

    def test_known_receiver_merge(self):
        self.assertIn(
            self.loc("separate", "read", "x"),
            self.g.search([self.loc("separate", "write", "x")]),
        )

    def test_oracle(self):
        pairs = read("variable-pairs")
        self.assertEqual(len(pairs), 230)
        self.assertTrue(all(r["codeql"] == r["graph"] for r in pairs))
        self.assertEqual(
            Counter(r["scope"] for r in pairs if int(r["graph"])),
            {"global": 20, "local": 4},
        )
        self.assertEqual(len(read("codeql-variables")), 55)
        self.assertEqual(len(read("numbers")), 50)
        self.assertEqual(
            {
                r["line"]
                for r in read("variable-dependence")
                if not r["exception_operand"]
            },
            {"35", "41"},
        )

    def test_counter(self):
        rows = read("counts")
        self.assertEqual(len(rows), 180)
        failures = [r for r in rows if r["frames"]]
        self.assertEqual(len(failures), 34)
        self.assertTrue(
            all(
                r["separate"] == "false"
                and r["revision"] == "parent"
                and int(r["read_value"]) < 0
                for r in failures
            )
        )
        self.assertEqual(
            {
                r["terminals"]
                for r in failures
                if r["started"] == "1" and len(r["terminals"]) == 2
            },
            {"CC", "CF", "FC", "FF"},
        )
        self.assertEqual(
            {r["operation"] for r in read("counts-paths")},
            {"Completed", "Failed", "InProgress"},
        )

    def test_object_identity(self):
        r = [x for x in read("variable-state") if x["source"] == "constructor_input"]
        self.assertEqual(
            [(x["identity_path"], x["jvm_input_aliases"]) for x in r],
            [("1", "6"), ("0", "0")],
        )
