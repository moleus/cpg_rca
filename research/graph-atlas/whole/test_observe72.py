import unittest

import numpy as np

from whole.branches72 import predict
from whole.audit_branches72 import ceiling_credit
from whole.observe72 import measure
from whole.test_turns67 import sample
from whole.turns67 import tree


class Movements(unittest.TestCase):
    def setUp(self):
        self.info=tree(sample(),6,5)
        self.base=np.array([1,2,3,12,11,4,5,6,7,8,9,10])
        self.attrs=np.array([[1]*6+[-1]*6,[1]+[0]*5+[-1]*6,[-1]*12])
        self.deep=np.array([self.info[3][1:],[-1]*6])

    def data(self):
        orders,routes=predict(self.base,self.attrs,self.deep,self.info)
        return measure(self.attrs,self.deep,self.info,orders,routes)

    def test_multiple_edits_have_single_report_credit(self):
        self.assertEqual(ceiling_credit(0,96),1)
        self.assertEqual(ceiling_credit(1,2),1)
        self.assertEqual(ceiling_credit(0,0),0)

    def test_enter_and_drop(self):
        rows=self.data()
        r=rows["branch"]
        self.assertEqual((r["inIDs"],r["outIDs"]),("4 5","11 12"))
        self.assertEqual((r["entered"],r["dropped"]),(2,2))
        self.assertEqual(rows["rotated"]["inIDs"],"5")

    def test_worst_ties_change_number_of_slots(self):
        self.base[-3:]=[9,9,10]
        r=self.data()["branch"]
        self.assertEqual((r["beforeN"],r["afterN"]),(10,9))
        self.assertEqual((r["entered"],r["dropped"]),(2,3))

    def test_production_root(self):
        self.attrs[0,0]=0
        for r in self.data().values():
            self.assertEqual((r["roots"],r["prodRoots"],r["support"],r["up"],r["down"]),(1,0,0,0,0))

    def test_mapped_but_no_support(self):
        self.attrs[0,2]=0
        for r in self.data().values():
            self.assertEqual((r["prodRoots"],r["support"],r["entered"]),(1,0,0))


if __name__=="__main__":
    unittest.main()
