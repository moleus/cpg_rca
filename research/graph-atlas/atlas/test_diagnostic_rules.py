"""Small compiler-only programs. These units are parsed, never run."""

import unittest
import numpy as np
from whole.choice import worst
from .diagnostic_rules import compiler, screen, variants


def record(*logs, frames=()):
    return dict(logs=list(logs), headers=[], frames=list(frames), extra=[])


def inspect(code, obs):
    return compiler(screen(obs), {"Probe.java": code.encode()}, lambda _: True)


def null_case(code):
    line = next(i for i, s in enumerate(code.splitlines(), 1) if "/*point*/" in s)
    obs = record("java.lang.NullPointerException", frames=[f"Probe.read(Probe.java:{line})"])
    return inspect(code, obs)


class Diagnostics(unittest.TestCase):
    def test_channels(self):
        for name in ("title", "fix", "issue", "gold", "description", "file"):
            with self.assertRaises(ValueError):
                screen(dict(record(), **{name: "text"}))
        for line in ("in GROUP BY", "java.sql.SQLException: socket is closed", "NullPointerException",
                     "not a number", "java.sql.SQLException: SELECT col FROM t WHERE predicate"):
            self.assertFalse(any(screen(record(line))))

    def test_field(self):
        code = """class Probe {
            private String value;
            Probe(String value) {}
            int read() { return value.length(); } /*point*/
        }"""
        r = null_case(code)
        self.assertEqual([(m["kind"], m["tier"], m["line"], m["source_line"]) for m in r["marks"]],
                         [("field", 2, 4, 2)])
        for src in (
            code.replace("value;", 'value = "";'),
            code.replace("{}", "{this.value = value;}"),
            code.replace("String value)", "Object value)"),
            code.replace("return value", 'String value = ""; return value'),
            code.replace("{}", "{ this(1); } Probe(int unused) {}"),
            code.replace("private", "private static"),
            code.replace("{}", "{} void assign(String x) {this.value=x;}"),
        ):
            self.assertFalse(null_case(src)["marks"])
        self.assertTrue(null_case(code.replace("return value", "return this.value"))["marks"])

    def test_indexed(self):
        code = """interface Pick { String at(int n); String at(String tag); boolean supportsAccess(); }
            class Probe implements Pick {
              public String at(int n) { throw new IllegalStateException("Container cannot be converted to vector " + n); }
              public String at(String tag) { return tag; }
              public boolean supportsAccess() { return false; }
            }
            class Other { String at(int n) { return ""; } }
            class Use {
              String one(Pick p){return p.at(0);}
              String two(Pick p,int n){return p.at(n);}
              String three(Pick p){if(p.supportsAccess()) return p.at(1); return "";}
              String other(Other p){return p.at(0);}
              String overload(Pick p){return p.at("x");}
            }"""
        obs = record("Container cannot be converted to vector java.util.ArrayList")
        r = inspect(code, obs)
        self.assertEqual([(m["line"], m["tier"]) for m in r["marks"]], [(9, 2), (10, 1), (11, 1)])
        self.assertEqual(r["counts"]["interfaces"], 1)
        self.assertEqual(r["counts"]["incompatibleCall"], 2)
        duplicate = code + """
            class Duplicate { void bad(int n) {
              throw new IllegalStateException("Container cannot be converted to vector " + n);
            }}"""
        self.assertFalse(inspect(duplicate, obs)["marks"])
        self.assertFalse(inspect(code.replace("converted to vector", "converted from vector"), obs)["marks"])
        self.assertFalse(inspect(code.replace("Container cannot be converted to vector ", "cannot be "), obs)["marks"])

    def test_clauses(self):
        code = """class Probe {
            String make() {return "";}
            String next() {return "";}
            String outer(String x) {return x;}
            void build() {
                StringBuilder b = new StringBuilder();
                String v = make();
                b.append("ORDER BY ").append(v);
                b.append("GROUP BY ").append(next());
                b.append("ORDER BY ").append(outer(next()));
            }
        }"""
        obs = record("java.sql.SQLException: invalid expression in ORDER BY")
        r = inspect(code, obs)
        self.assertEqual([m["detail"] for m in r["marks"] if m["kind"] == "producer"], [2, 4])
        self.assertEqual([m["tier"] for m in r["marks"]], [2, 1, 2, 1])
        for src in (code.replace("String v = make();", "String v = make(); v = next();"),
                    code.replace("String v = make();", "String v; if (b.length()>0) v=make();"),
                    code.replace("String v = make();", "String v = String.valueOf(make());")):
            self.assertEqual(len(inspect(src, obs)["marks"]), 2)
        self.assertFalse(inspect(code.replace("ORDER BY ", "prefix ORDER BY "), obs)["marks"])
        self.assertFalse(inspect(code, record("SQLException: invalid in ORDER BY or in GROUP BY"))["marks"])
        self.assertFalse(inspect(code.replace("StringBuilder", "Fake") +
                                 "class Fake {Fake append(String s){return this;}}", obs)["marks"])

    def test_ties_and_identity(self):
        scores = np.array([3., 1., 1., 0.])
        levels = dict(field=np.zeros(4), dispatch=np.array([0, 1, 1, 2]), clause=np.zeros(4))
        levels["including_tests"] = levels["dispatch"]
        arms = {name: v for name, _, v in variants(scores, levels)}
        self.assertIs(arms["field"], scores)
        self.assertEqual(worst(arms["union"]).tolist(), [4, 3, 3, 1])
        self.assertEqual(worst(arms["flat_union"]).tolist(), [4, 2, 2, 3])


if __name__ == "__main__":
    unittest.main()
