"""Scratch reader tests. Run with python3 -Bm whole.test_intake19 "$W"."""
import hashlib
import unittest
from unittest.mock import patch
from whole.choice import HEADER,labels_for,worst
from whole.evaluate19 import compare,depth,subsets
from whole.predict19 import rank,MODELS,previous,policy,credits
from whole.parser19 import parser,ENUM
from whole.worker import Worker
import numpy as np
import gzip
import json


class TestNineteen(unittest.TestCase):
    def test_denominators(self):
        self.assertEqual(compare([], "m")["fraction"],"")
        self.assertEqual(compare([], "m")["need"],"")
        rows=[dict(repo="one",registered=8,m=0),dict(repo="one",registered=0,m=7),
              dict(repo="two",registered=11,m=10)]
        out=compare(rows,"m")
        self.assertEqual([out[k] for k in ("hits","need","gains","losses","p_project")],[2,3,2,1,1.0])

    def test_distance(self):
        self.assertEqual(depth([-1,11,0,9]),0)
        self.assertEqual(depth([-1,12,35]),12)
        self.assertEqual(depth([]),-1)
        self.assertEqual(depth([-1]),-1)
        self.assertEqual(subsets([])["primary"],[])

    def test_positions(self):
        self.assertEqual(worst(np.array([2,4,4,0])).tolist(),[3,2,2,4])
        self.assertEqual(labels_for(["a","a","b"],{"a","b","z"}).tolist(),[False,False,True])

    def test_guard_adapter(self):
        rows=[["",i,"p/F.java:1-1 f","1"]+["0"]*(len(HEADER)-4) for i in ("1","2","u1")]
        data={c:{1:20} for c in policy.CHANNELS}
        base={c:np.ones(3) for c in previous.MODELS}
        with patch.object(previous,"apply",return_value=(base,{}, {},[],[])):
            scores,*_=rank(rows,None,None,None,None,data,None)
            self.assertEqual(tuple(scores),MODELS)
            self.assertEqual(worst(scores["mass_agreement"]).tolist(),[1,3,3])
            rows[0][0]="group"
            with self.assertRaises(AssertionError):
                rank(rows,None,None,None,None,data,None)

    def test_channels(self):
        encoded=gzip.compress(json.dumps({c:{"5":1} for c in policy.CHANNELS}).encode())
        checks=[dict(credits=hashlib.sha256(encoded).hexdigest(),channel=c,units=1,nonzero=1) for c in policy.CHANNELS]
        self.assertEqual(credits(encoded,checks)["wide"],{5:1})
        with self.assertRaises(AssertionError):
            credits(encoded,checks[:2])

    def test_recovery(self):
        def run(src,tag):
            worker=Worker(heap=512,cpus=1,extra=True,log_info=True)
            out=hashlib.sha256()
            with parser(tag):
                try:
                    r=worker.run({"A.java":src},{},lambda p: True,out.update)
                    return (r["parsed"],r["syntax"],r["methods"]),out.hexdigest()
                finally:
                    worker.close()
        good=b"public class A { enum T {OK, FAIL} T f(T v){return v;} }"
        bad=b"import java.util.Enumeration; public class A { void f(){ for (Enumeration enum = null; enum.hasMoreElements(); ) { } } }"
        self.assertEqual(run(good,"stock"),run(good,ENUM))
        with self.assertRaises(RuntimeError):
            run(bad,"stock")
        self.assertEqual(run(bad,ENUM)[0],(1,2,1))


if __name__=="__main__":
    assert __debug__
    previous.check_lock()
    unittest.main(argv=["test_intake19"])
