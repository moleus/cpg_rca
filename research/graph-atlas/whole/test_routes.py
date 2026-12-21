"""Small unlabelled controls for the historical panel."""
import unittest
import numpy as np
from routes_seal import ARMS, promote, tiers, worst
from routes_extract import path

class TestRoutes(unittest.TestCase):
    def test_scopes(self):
        points = [dict(id=str(n),kind=k,mode=str(m),returns=str(c)) for n,k,m,c in (
            (1,"predicate",3,1),(2,"predicate",4,2),(3,"argument",4,2),
            (4,"carried",4,1),(5,"inline",4,1),(6,"field",4,1),
            (7,"parameter",4,1),(8,"local",4,1),(9,"inline",4,1))]
        got = tiers(points,set("12345678"))
        self.assertEqual(len(got),17)
        self.assertEqual(got["predicate_both"],set("12"))
        self.assertEqual(got["forwarded_both"],{"2"})
        self.assertEqual(got["argument_both"],{"3"})
        self.assertEqual(got["primary"],set("45"))
        self.assertEqual(got["combined"],set("1245"))
        self.assertFalse(any(tiers([],set("1")).values()))

    def test_order(self):
        v = np.array([3,3,2,1,1,0.])
        mask = np.array([0,0,1,1,1,0],bool)
        self.assertEqual(worst(promote(v,mask)).tolist(),[5,5,1,3,3,6])
        self.assertIs(promote(v,~np.ones(6,bool)),v)
        with self.assertRaises(AssertionError):
            promote(v,np.array([False]))

    def test_path(self):
        self.assertEqual(path({1:(0,),2:(1,)},2),[1,2])
        for bad in ({1:(1,)},{1:(2,)}):
            with self.assertRaises(AssertionError):
                path(bad,1)

if __name__=="__main__":
    unittest.main()
