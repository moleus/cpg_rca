"""Integrity checks and counterexamples to a causal interpretation of static marks."""

import itertools
import unittest
from fractions import Fraction

import numpy as np
from .diagnostic_quality import holm, sign_flip
from .diagnostic_tables import DEFAULT, GROUPS, audit, read
from .diagnostic_verify import measure
from .test_diagnostic_rules import inspect, null_case, record


class AuditChecks(unittest.TestCase):
    def test_clusters(self):
        for changes in ([], [0], [1,-1], [1,1,1], [3,0,-1,7,-4]):
            outcomes = [abs(sum(s*x for s,x in zip(signs,changes))) for signs in
                        itertools.product([-1,1], repeat=len(changes))]
            ref = Fraction(sum(y >= abs(sum(changes)) for y in outcomes), len(outcomes))
            self.assertEqual(sign_flip(changes),ref)
        p = dict(a=Fraction(16,1000), b=Fraction(12,1000), c=Fraction(3,10))
        self.assertEqual(holm(p),dict(a=Fraction(36,1000),b=Fraction(36,1000),c=p["c"]))

    def test_worst_block(self):
        rows = [("x",str(i),v) for i,v in enumerate("abcd",1)]
        score = np.array([4,3,2,2])
        position, _ = measure(rows,score,{"c"})
        self.assertEqual(position([],"union")["rank"],4)
        marks = [dict(kind="field",production=1,id=i,tier=2) for i in [3,4]]
        self.assertEqual(position(marks,"union")["rank"],2)
        self.assertEqual(position(marks,"union")["tied"],2)
        self.assertEqual(position(marks,"no_field")["rank"],4)

    def test_reject_changes(self):
        for group in GROUPS:
            cases, ranks, marks = [read(DEFAULT/group/(n+".csv")) for n in ("cases","ranks","marks")]
            audit(group,cases,ranks,marks)
            with self.assertRaises(AssertionError):
                audit(group,cases[1:],ranks,marks)
            for patch in (dict(tied="0"),dict(pool="0"),dict(score_sha256="changed")):
                with self.assertRaises(AssertionError):
                    audit(group,cases,[ranks[0] | patch, *ranks[1:]],marks)


class Limits(unittest.TestCase):
    # Positive marks below deliberately document insufficient evidence.
    def test_same_line(self):
        code = """class Probe {
            private String value;
            Probe(String value) {}
            int read(String other) { return other.length() + (value == null ? 0 : value.length()); } /*point*/
        }"""
        r = null_case(code)
        self.assertEqual([m["kind"] for m in r["marks"]], ["field"])

    def test_alternate_implementation(self):
        code = """interface Pick { String at(int n); }
            class Probe implements Pick {
              public String at(int n) { throw new IllegalStateException("Container cannot be converted to vector " + n); }
            }
            class Other implements Pick { public String at(int n) { return ""; } }
            class Use {
              String one(){ Pick p = new Other(); return p.at(0); }
            }"""
        obs = record("Container cannot be converted to vector java.util.ArrayList")
        r = inspect(code,obs)
        self.assertEqual(r["counts"]["implementations"],2)
        self.assertEqual([m["kind"] for m in r["marks"]], ["dispatch"])
        self.assertFalse(inspect(code.replace("Pick p =", "Other p ="),obs)["marks"])

    def test_independent_queries(self):
        code = """class Probe {
            String left() { return "x"; }
            String right() { return "y"; }
            void a(StringBuilder b) { b.append("GROUP BY ").append(left()); }
            void b(StringBuilder b) { b.append("GROUP BY ").append(right()); }
        }"""
        r = inspect(code,record("java.sql.SQLException: error near GROUP BY"))
        self.assertEqual(len({m["id"] for m in r["marks"] if m["kind"]=="producer"}),2)
