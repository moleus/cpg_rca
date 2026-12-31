import unittest
from score import examples, exhaustive, audit


class Denominator(unittest.TestCase):
    def test_selective(self):
        r = examples()['tie_broken']
        self.assertEqual([r[k]['fixed']['recall'] for k in ('own','upstream')], [.5,.5])
        self.assertEqual([r[k]['conditional_recall'] for k in ('own','upstream')], [1,0])
        self.assertEqual(r['own']['fixed']['precision'], .5)
        self.assertEqual(examples()['both_flagged'], r)

    def test_neutral(self):
        for k in ('own', 'upstream'):
            self.assertEqual(examples()['joint_miss'][k]['conditional_recall'], 1)
            self.assertEqual(examples()['no_flag'][k]['conditional_recall'], .5)

    def test_missing_and_unknown(self):
        r = audit({1}, set(), {1,2,3}, {1}, {2})
        self.assertIsNone(r['own']['fixed']['precision'])
        self.assertIsNone(r['upstream']['conditional_recall'])
        self.assertEqual(r['own']['fixed']['missing'], 1)
        self.assertEqual(r['upstream']['fixed']['extra'], 1)
        with self.assertRaises(ValueError):
            audit({1}, set(), set(), set(), {1})

    def test_sign(self):
        t = exhaustive()
        self.assertEqual(sum(t['own'].values()), 512)
        self.assertEqual(t['own']['decrease'], 0)
        self.assertGreater(t['own']['increase'], 0)
        self.assertGreater(t['upstream']['decrease'], 0)
        self.assertGreater(t['upstream']['increase'], 0)


class Universe(unittest.TestCase):
    def test_graph_cannot_shrink_oracle(self):
        from evaluate import summarize
        a, b = ('p', 'caller'), ('p', 'callee')
        methods = {a, b}
        ref = (methods, methods, [(a, 'fixed', 'callee', ['callee'])])
        own = {'p': dict(methods=['caller', 'callee'], edges=[], direct=[], flagged=[])}
        missing = {'p': dict(methods=['caller'], edges=[], external_edges=0)}
        r = summarize(ref, own, missing)
        self.assertEqual(r['pairs'], 4)
        self.assertEqual(r['mapping']['joern']['missing_declarations'], 1)
        self.assertEqual(r['fixed_universe']['joern']['missing'], 1)
        self.assertEqual(r['filter']['expected'], 1)
        with self.assertRaises(ValueError):
            summarize(ref, own, {})

    def test_virtual_targets_and_abstract(self):
        from evaluate import summarize
        a, b, c, abstract = [('p', key) for key in 'abcd']
        ref = ({a, b, c, abstract}, {a, b, c}, [(a, 'virtual', 'd', ['b', 'c'])])
        own = {'p': dict(methods=list('abcd'), edges=[['a','d'], ['a','b']],
                         direct=[], flagged=[['a','c']])}
        other = {'p': dict(methods=list('abcd'), edges=[['a','c']], external_edges=0)}
        r = summarize(ref, own, other)
        self.assertEqual(r['filter']['expected'], 2)
        self.assertEqual(r['filter']['conditional_expected'], 1)
        self.assertEqual(r['fixed_universe']['old']['extra'], 0)
        self.assertEqual(r['no_virtual_callers']['expected'], 0)
        self.assertEqual(r['virtual_multiple_bodies'], 1)
