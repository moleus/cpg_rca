"""Controls on made-up report labels only."""
import unittest
from whole import evaluate20 as e
from whole.scope20 import label_scope


class Evaluation(unittest.TestCase):
    def test_denominator(self):
        zero=e.estimate([])
        self.assertEqual([zero[k] for k in ("pass80","need","registered_rate","distant_rate")],[""]*4)
        one=dict(repo="A",registered_hit=0,distant_hit=1,old_registered=0,old_distant=10,mapped=1)
        missing=dict(repo="B",registered_hit=0,distant_hit=0,old_registered=0,old_distant=0,mapped=0)
        sample=e.estimate([one]*4+[missing])
        self.assertEqual([sample[k] for k in ("n","need","pass80","unmapped","gained","old_distant")],[5,4,1,1,4,4])
        self.assertEqual(e.estimate([one]*4+[missing]*2)["pass80"],0)

    def test_distances(self):
        self.assertEqual(e.minimum([]),-1)
        self.assertEqual(e.minimum([-1,0,6,3]),3)
        self.assertEqual(e.minimum([-1,5,1]),1)
        self.assertEqual(e.minimum([-1,0]),-1)

    def test_scopes(self):
        a,b,c="X.java:1-4 f","X.java:2-3 g","Y.java:1-2 h"
        self.assertEqual(label_scope(set(),[a],{c}),"unmapped")
        self.assertEqual(label_scope({c},[],set()),"unresolved")
        self.assertEqual(label_scope({a,b},[a],set()),"logger")
        self.assertEqual(label_scope({b},[a],{b}),"same_file")
        self.assertEqual(label_scope({c},[a],{c}),"adjacent")
        self.assertEqual(label_scope({c},[a],set()),"remote")

    def test_no_credit_for_ambiguous_names(self):
        rows=[["","1","X"],["","2","X"],["","3","Y"],["","u1","Z"]]
        self.assertEqual(list(e.targets_for(rows,{"X","Z","unknown"})),[3])

    def test_project_not_report(self):
        gain=dict(repo="X",a=0,b=1)
        result=e.paired([gain,gain,gain,dict(repo="B",a=1,b=0)],"a","b")
        self.assertEqual((result["projects"],result["lost"],result["gained"],result["p_project"]),(2,1,3,1))
        self.assertEqual((result["omit_min_pp"],result["omit_max_pp"]),(-100,100))


if __name__=="__main__":
    unittest.main(argv=["synthetic"])
