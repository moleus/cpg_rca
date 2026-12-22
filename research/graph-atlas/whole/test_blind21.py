"""Small synthetic cross-checks of the registered chain, independently of any issue."""
import gzip
import unittest
import numpy as np
from atlas import intake18_predict
from whole import blind21 as b


def candidates():
    role=["0","-1","-1","-1","-1","-1","-1","0","0","0"]
    return [["",str(i),f"src/Tested.java:{i}-{i} operation","1",str(i%3),*role,*role] for i in range(1,17)]


class Blind(unittest.TestCase):
    def test_registered(self):
        rows=candidates()
        rows[-1][1]="u1"
        rows[0][15]="1"
        rows[2][3]="0"
        depth=np.full((2,15),-1,dtype="<i4")
        depth[0,1]=2
        depth[0,3]=3
        weights=b.transfer.models("future")
        record=dict(logs=["ERROR: cannot finish"],headers=[],frames=[],extra=[])
        for x in (np.zeros((16,5)),np.random.default_rng(42).random((16,5))):
            ref=intake18_predict.apply(rows,x,weights,{},record,b.PRODUCT)[0]["registered"]
            scores,ranks,n,support=b.rank(rows,x,weights,{"src/Tested.java":b"pass();\n"*16},record,depth)
            self.assertEqual(support[:4],(0,0,0,0))
            np.testing.assert_array_equal(scores["registered"],ref)
            self.assertEqual(n,12)
            self.assertTrue(np.all(ranks["distant"][3:15]<=12))
            self.assertEqual(set(scores),set(b.ORDERS))
        rows[0][0]="id"
        with self.assertRaises(AssertionError):
            b.rank(rows,x,weights,{},record,depth)

    def test_graph_alignment(self):
        rows=candidates()[:2]
        raw=b"".join(("R\t"+r[1]+"\t"+r[2]+"\t0"*7+"\n").encode() for r in rows)
        raw+=b"Z\t0\tdeep_receiver\tdeep_bothcall\nZ\t1\t-1\t3\nD\td\n"
        blob=gzip.compress(raw)
        g=dict(methods=2,sha256=b.digest(blob),digest="d")
        dist,h=b.distances(blob,g,rows)
        self.assertEqual(h,b.digest(raw))
        self.assertEqual(dist.tolist(),[[3,-1],[-1,-1]])
        for i,v in ((1,"3"),(2,"unknown"),(15,"3"),(19,"4"),(3,"0")):
            r=[r.copy() for r in rows]
            r[0][i]=v
            with self.assertRaises(AssertionError):
                b.distances(blob,g,r)
        with self.assertRaises(AssertionError):
            b.distances(blob+b"!",g,rows)
