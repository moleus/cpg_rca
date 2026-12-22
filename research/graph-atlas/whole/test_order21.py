"""Small input-only controls for worst ranks and non-crossing ties."""
import unittest
import numpy as np
from whole.order21 import digest,validate


class Check(unittest.TestCase):
    def test_ties(self):
        for size in (2,10,11,101):
            for width in (1,3,size):
                ranks=np.minimum(((np.arange(size)//width)+1)*width,size).astype("<i8")
                cutoff=ranks[9] if size>=10 else size+1
                r=dict(ahead=int((ranks<cutoff).sum()),tied=int((ranks==cutoff).sum()),worst=digest(ranks.tobytes()))
                validate(r,ranks,size)
                validate(r,ranks.astype("<i4"),size)
                with self.assertRaises(AssertionError):
                    validate(dict(r,tied=1+r["tied"]),ranks,size)

    def test_reject_best_tie(self):
        ranks=np.array([1,1,3,4,5,6,7,8,9,10],dtype="<i8")
        r=dict(ahead=9,tied=1,worst=digest(ranks.tobytes()))
        with self.assertRaises(AssertionError):
            validate(r,ranks,len(ranks))


if __name__=="__main__":
    unittest.main()
