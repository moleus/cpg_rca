"""Small independent checks. No external inputs required."""
import unittest
import numpy as np
from graph import draw, subseed, N_DRAWS
from predict import lexical, scores_to_ranks
from prepare import TEXT_KEYS
from settle import holm, pair_counts, ci_cluster, assess, MISS, summary


def reference(n,edges,obs):
    d=np.zeros(n,dtype=int)
    near=set(obs)
    for step in (1,2):
        new={b for a,b in edges if a in near} | {a for a,b in edges if b in near}
        d[list(new-near)]=step
        near |= new
    return d


class TestSwaps(unittest.TestCase):
    def setUp(self):
        self.edges=np.array([[0,1],[0,2],[0,3],[2,1],[3,4],[5,4],[5,6],[1,6],[7,2]])
        self.queries=[[0,2],[1],[6],[],[8]]

    def test_each_draw_against_oracle(self):
        e=self.edges
        d, audit, destinations=draw(9,e,self.queries,subseed(12),draws=36,debug=True)
        for i,col in enumerate([e[:,1], *destinations]):
            edges=np.stack((e[:,0],col),axis=1)
            self.assertTrue((edges[:,0]!=edges[:,1]).all())
            self.assertEqual(len(set(map(tuple,edges))),len(e))
            for j in (0,1):
                np.testing.assert_array_equal(np.bincount(e[:,j]),np.bincount(edges[:,j]))
            for q,query in enumerate(self.queries):
                np.testing.assert_array_equal(d[i,q],reference(9,edges,query))
            if i:
                overlap=len(set(map(tuple,e)) & set(map(tuple,edges)))/len(e)
                self.assertAlmostEqual(audit[i,1],overlap)
        self.assertTrue(np.any(audit[1:,1]<1))

    def test_seed_replay(self):
        a,b=[draw(9,self.edges,self.queries,subseed(99),24,True) for _ in range(2)]
        for x,y in zip(a,b):
            np.testing.assert_array_equal(x,y)

    def test_no_edges(self):
        d,_,_=draw(4,np.empty((0,2),int),[[1],[]],3,draws=5)
        self.assertFalse(d.any())

    def test_refuse_non_simple(self):
        for edges in ([[1,1]], [[0,1],[0,1]], [[0,5]]):
            with self.assertRaises(ValueError):
                draw(4,edges,[[1]],1,draws=2)

    def test_degree_only_invariant(self):
        d,_,dst=draw(9,self.edges,[[]],334,debug=True)
        text=np.linspace(0,1,9)
        deg=np.bincount(self.edges.ravel(),minlength=9)
        ranks=scores_to_ranks(text,deg,d[:,0])
        self.assertTrue(np.all(ranks[1:]==ranks[1]))
        for col in dst:
            actual=np.bincount(np.r_[self.edges[:,0],col],minlength=9)
            np.testing.assert_array_equal(actual,deg)


class TestAnalysis(unittest.TestCase):
    def test_text_ties_and_zero(self):
        f={k:np.zeros(3) for k in TEXT_KEYS}
        for k in ['f_file_stack','f_file_log','f_class_log','f_class_stack']:
            f[k][:]=99
        f['t_bm_text'][:]=[1,2,2]
        np.testing.assert_allclose(lexical(f),[20/22,20/20.5,20/20.5])
        f['t_bm_text'][:]=0
        self.assertFalse(lexical(f).any())

    def test_missing_and_worst_ties(self):
        d=np.zeros((N_DRAWS+1,3),int)
        ranks=scores_to_ranks(np.array([1.,1.,.2]),np.zeros(3),d)
        self.assertTrue((ranks==np.array([2,2,3])).all())
        row=assess(ranks,np.array([False]*3),np.zeros(3),d[0])
        self.assertTrue((row['best']==MISS).all())

    def test_paired(self):
        self.assertEqual(pair_counts(np.array([1,0,1,0]),np.array([1,1,0,0])),
                         dict(win=1,loss=1,both=1,neither=1))

    def test_holm(self):
        np.testing.assert_allclose(holm([.05,.001,.04,.5]),[.12,.004,.12,.5])

    def test_cluster_weighting(self):
        x=np.array([1,1,1,-1])[:,None]
        ci,n=ci_cluster(x,[0,0,0,1],13)
        self.assertEqual(n,2)
        np.testing.assert_array_equal(ci,[[-1,1]])

    def test_no_effect_tail_includes_ties(self):
        rows=[dict(best=np.ones(N_DRAWS+3),project='a',year=i) for i in [1,2]]
        row=summary(rows,1,10)
        self.assertEqual(row['p'],1)
        self.assertEqual(row['tests']['G-null']['ci95_pp'],[0.,0.])


if __name__ == '__main__':
    unittest.main()
