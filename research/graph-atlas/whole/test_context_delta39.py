import itertools
from collections import Counter
import unittest
from whole.context_delta39 import joint,distribution


class ContextDelta(unittest.TestCase):
    def test_strata(self):
        for n in range(1,7):
            for m in range(1,n+1):
                for a in range(n+1):
                    for b in range(n+1):
                        for w in range(max(a,b),min(a+b,n)+1):
                            def group(draw):
                                return 2*int(min(draw)<a)+int(any(w-b<=i<w for i in draw))
                            c=Counter(map(group,itertools.combinations(range(n),m)))
                            self.assertEqual(joint([(n,a,b,w,m)]),tuple(c[k]/c.total() for k in range(4)))

    def test_combined(self):
        self.assertEqual(joint([]),(1.,0.,0.,0.))
        self.assertEqual(joint([(2,1,1,2,1)]*2),(0.,.25,.25,.5))
        d=distribution([dict(p_gain=.5,p_loss=.5,p_same=0.)]*2)
        self.assertEqual([d[i] for i in range(-2,3)],[.25,0,.5,0,.25])
