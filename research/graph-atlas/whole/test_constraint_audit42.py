"""Check the oracle upper bound and independent tie arithmetic on small exhaustive examples."""
import itertools
from unittest import TestCase
import numpy as np
from whole.constraint_audit42 import ideal,reconstruct
from whole.constraints42 import scores


def worst(v):
    return np.array([sum(q>=x for q in v) for x in v])


class ConstraintsAudit(TestCase):
    def test_bounds_and_ties(self):
        for base in map(np.array,([1,2,3,4],[2,2,3,4],[1,4,4,4],[4,4,4,4])):
            for raw in itertools.product((0,1,4),repeat=4):
                marks=np.array(raw,dtype=np.int8)
                control=np.roll(marks,2)
                actual=reconstruct(base,marks,control)
                for name,v in scores(base,marks,control).items():
                    np.testing.assert_array_equal(actual[name],worst(v))
                for ids in ([0,1],[3],[0,2,3]):
                    idx=np.array(ids)
                    possible=[]
                    for i in idx:
                        only=np.zeros(4,dtype=np.int8)
                        only[i]=marks[i]
                        possible.append(worst(scores(base,only,only)["contract"])[i])
                    self.assertEqual(min(possible),ideal(base,idx,marks))
                    self.assertLessEqual(min(possible),min(actual["contract"][idx]))

    def test_threshold(self):
        # A maximal bonus at rank 235 ties the tenth unboosted result at cost 15.
        base=np.arange(1,241)
        marks=np.full(240,4,dtype=np.int8)
        self.assertEqual(ideal(base,[233],marks),10)
        self.assertEqual(ideal(base,[234],marks),11)
        self.assertEqual(ideal(base,[],marks),0)
        base[9:11]=11
        self.assertEqual(ideal(base,[234],marks),10)
