"""Numerical and post-evaluation controls that use no seventeenth outcomes."""
import unittest

import numpy as np

from fifteenth_verify import BASE, sha
from seventeenth_totals import counts
from seventeenth_verify import compare_vector, promotions, recovered


class IndependentChecks(unittest.TestCase):
    def setUp(self):
        self.rows = [["case",str(n),f"method{n}",str(int(n!=4))] for n in range(1,5)]
        digest = sha("".join(r[1]+"\t"+r[2]+"\n" for r in self.rows).encode())
        self.info = dict(declarations=4,order=digest,compiler_order=digest,compiler_methods=4,
                         compiler_visited=4,trigger="1",sites=5,field=1,dispatch=2,clause=1,tier1=1,tier2=2)

    def test_mask_and_tiers(self):
        points = [dict(kind=kind,id=str(i),tier=level,flag=mask,production=self.rows[i-1][3])
                  for i,kind,level,mask in [(1,"field",2,1),(1,"dispatch",1,3),(2,"dispatch",2,1),
                                            (3,"assembly",1,0),(4,"dispatch",2,1)]]
        t = promotions(self.rows,points,self.info)
        self.assertEqual(t["union"].tolist(),[2,2,1,0])
        self.assertEqual(t["dispatch"].tolist(),[1,2,0,0])
        points[1]["tier"] = 2
        with self.assertRaises(AssertionError):
            promotions(self.rows,points,self.info)

    def test_nonzero_matrix(self):
        data = np.zeros((4,4),dtype="<i2")
        data[1,1] = 2
        row = dict(id="2",negative_end=0,charset=2,cast=0,initialization=0)
        ref = dict(matched=1,matrix=sha(data.tobytes()))
        self.assertEqual(recovered(self.rows,[row],ref).tolist(),[0,2,0,0])
        with self.assertRaises(AssertionError):
            recovered(self.rows,[row|{"charset":1}],ref)

    def test_tied_cutoff(self):
        values = np.array([3]*9+[2,2,1],dtype=float)
        rec = dict(scores=sha(values.astype("<f8").tobytes()),cutoff=2,ahead=9,tied=2)
        rank = dict(ahead=9,tied=2,rank=11)
        compare_vector(values,[9,11],rec,rank)
        with self.assertRaises(AssertionError):
            compare_vector(values,[9,11],rec,rank|{"rank":10})
        compare_vector(values,[],rec,dict(ahead="",tied="",rank="0"))

    def test_previous_coverage(self):
        for view in ("prior","all"):
            summary = {r["measure"]:r for r in counts(view,BASE/"sixteenth",27) if r["group"]=="intake"}
            self.assertEqual(summary["parsed"]["total"],59796)
            self.assertEqual(summary["declarations"]["total"],446157)
            self.assertEqual(summary["var_unmapped"]["total"],81)
            self.assertEqual(summary["unvisitedSites"]["total"],0)
