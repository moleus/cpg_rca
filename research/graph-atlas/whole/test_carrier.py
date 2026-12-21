"""In-memory Java fixtures for the analyzer. No class generation or application run."""
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from carrier_scan import Scan, Site, build, select, worker_for


class LogChoice(unittest.TestCase):
    def setUp(self):
        self.site = Site(18,9,112,"WARNING",("Reading document [","] failed"))
        self.info = Site(20,9,113,"INFO",self.site.parts)
        self.msg = "2030-01-30 WARN Reading document [A] failed"

    def test_level_separates_same_words(self):
        self.assertEqual(select(self.msg,[self.site,self.info]),("unique",(18,20),(18,)))
        self.assertEqual(select(self.msg,[self.info])[0],"no_match")

    def test_duplicate_is_ambiguous(self):
        other = self.site._replace(id=22,line=115)
        self.assertEqual(select(self.msg,[self.site,other]),("ambiguous",(18,22),(18,22)))

    def test_require_meaningful_literals_in_order(self):
        for text in ("WARN failed reading document","WARN Reading document","WARN Reading documenter failed"):
            self.assertEqual(select(text,[self.site])[0],"no_match")
        self.assertEqual(select("WARN failed",[self.site._replace(parts=("failed",))])[0],"no_match")
        self.assertEqual(select("Reading document failed",[self.site])[0],"missing_level")


SOURCE = b"""
import java.util.*;
import java.util.logging.*;
class TestProbe {
    Logger log;
    void consume(Object x) {}
    void positive(String s) {
        List<String> a = new Vector<>();
        a.add(s); consume(a.get(0));
        Vector<String> v = new Vector<>();
        v.add(s); consume(v.get(1));
        String[] buf = new String[1];
        buf[0] = s; consume(buf);
        StringBuffer b = new StringBuffer();
        b.append(s); consume(b.toString());
        StringBuilder d = new StringBuilder();
        d.append(s); consume(d.toString());
    }
    void other(String s) {
        List<String> a = new Vector<>(), b = new Vector<>();
        a.add(s); consume(b.get(0));
        String[] x = new String[1], y = new String[1];
        x[0] = s; consume(y);
        StringBuffer i = new StringBuffer(), j = new StringBuffer();
        i.append(s); consume(j.toString());
    }
    void reverse(String s) {
        List<String> a = new Vector<>();
        consume(a.get(0)); a.add(s);
        String[] x = new String[1];
        consume(x); x[0] = s;
        StringBuilder b = new StringBuilder();
        consume(b.toString()); b.append(s);
    }
    void wrongShape(String s) {
        List<String> a = new Vector<>();
        a.add(0,s); consume(a.get(0));
        String[] x = new String[1];
        x[0] = s; consume(x[0]);
        StringBuilder b = new StringBuilder();
        b.append(s); b = new StringBuilder(); consume(b.toString());
    }
    void shadow(String s) {
        { List<String> a = new Vector<>(); a.add(s); }
        { List<String> a = new Vector<>(); consume(a.get(0)); }
    }
    void nested(String s) {
        List<String> a = new Vector<>();
        a.add(a.get(0));
    }
    void logging(String s) {
        log.log(Level.INFO, "Reading document [" + s + "] failed");
        log.log(Level.WARNING, "Reading document [" + s + "] failed");
        log.log(Level.WARNING, "Reading document [" + s + "] failed");
    }
}
"""


class ProbeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as d:
            worker = worker_for(build(Path(d)))
            lines = SOURCE.splitlines()
            start = next(i for i,s in enumerate(lines,1) if b"void logging(" in s)
            seeds = {"anchors":[f"TestProbe.java:{start}-{len(lines)} logging"]}
            try:
                cls.g = Scan(worker, {"TestProbe.java":SOURCE},seeds,lambda _: True,True)
            except BaseException:
                worker.proc.terminate()
                raise
            finally:
                worker.close()
        assert cls.g.stats["syntax"] == cls.g.stats["diagnostics"] == 0

    def families(self,name):
        return Counter(b.family for b in self.g.bridges if self.g.methods[b.owner].endswith(" "+name))

    def test_exact_local_including_both_buffer_types(self):
        self.assertEqual(self.families("positive"),{"list":2,"buffer":2,"array":1})
        self.assertEqual(len(self.g.bridges),5)

    def test_different_declarations(self):
        self.assertFalse(self.families("other"))
        self.assertFalse(self.families("shadow"))

    def test_read_before_write(self):
        self.assertFalse(self.families("reverse"))
        self.assertFalse(self.families("nested"))

    def test_arity_index_and_reassignment(self):
        self.assertFalse(self.families("wrongShape"))

    def test_multiple_calls_from_source(self):
        sites = list(self.g.sites.values())
        self.assertEqual(len(sites),3)
        self.assertEqual(select("WARNING: Reading document [test] failed",sites)[0],"ambiguous")
        self.assertEqual(select("INFO: Reading document [test] failed",sites)[0],"unique")
