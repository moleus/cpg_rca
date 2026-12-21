import unittest
from itertools import combinations
from whole.line_placebo import count


class Subsets(unittest.TestCase):
    def test_exact(self):
        for scores in [[4,3,3,2,1,1,1],[1]*7,list(range(7))]:
            for pool in [set(range(7)),{1,2,4,5},set()]:
                for targets in [set(),{0},{3},{0,1},{1,2,4},{3,6}]:
                    for k in range(len(pool)+1):
                        for limit in [1,3,5,10]:
                            wins=total=0
                            for group in combinations(pool,k):
                                keys=[(i in group,x) for i,x in enumerate(scores)]
                                total+=1
                                if targets:
                                    best=max(keys[i] for i in targets)
                                    wins+=sum(x>=best for x in keys)<=limit
                            self.assertEqual((wins,total),count(scores,pool,targets,k,limit))
