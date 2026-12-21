"""Check the closed-form missing probability by complete small enumerations."""
from fractions import Fraction
from itertools import product,combinations
import unittest

from intake18_sampling import failure


class Counts(unittest.TestCase):
    def test_exact(self):
        for size in range(7):
            for bits in product([True,False],repeat=size):
                for n in (1,2,3,5,10):
                    selected = list(combinations(bits,min(n,len(bits))))
                    miss = sum(not any(s) for s in selected)
                    self.assertEqual(failure(bits,n,"random"),Fraction(miss,len(selected)))

    def test_two_ends(self):
        bits = [False,False,True,False]
        self.assertEqual(failure(bits,3,"ends"),1)
        self.assertEqual(failure(bits,3,"first"),0)
        self.assertEqual(failure(bits,2,"last"),0)
        self.assertEqual(failure(bits,4,"ends"),0)
        self.assertEqual(failure([],2,"random"),1)


if __name__=="__main__":
    unittest.main()
