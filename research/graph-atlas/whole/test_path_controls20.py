"""Small checks that enumerate draws, including zero coverage and tied strata."""
import itertools
from unittest import TestCase
from whole import path_controls20 as pc,depth_curve20 as curve


class Controls(TestCase):
    def test_exact(self):
        for size in range(8):
            for reaches in range(size+1):
                for picks in range(size+1):
                    choices=list(itertools.combinations(range(size),picks))
                    success=sum(any(i<reaches for i in c) for c in choices)
                    self.assertAlmostEqual(pc.expected(size,reaches,picks),success/len(choices))
                    self.assertAlmostEqual(1-curve.complement(size,reaches,picks),success/len(choices))

    def test_groups(self):
        import numpy as np
        for distance in (-1,1,2,3,200):
            tags=np.array([distance]*8+[distance+1]*8,dtype=np.int64)*8+np.tile(np.arange(8),2)
            self.assertEqual(len(set(tags)),16)

    def test_excludes_impossible_counts(self):
        for args in ((1,2,0),(2,-1,1),(3,2,4)):
            with self.assertRaises(AssertionError):
                pc.expected(*args)
