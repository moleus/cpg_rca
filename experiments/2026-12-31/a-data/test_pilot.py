import unittest, math, json, csv
from pathlib import Path
from predict import diffuse, block, bm25, tokens, score
from analyze import read, upper, paired, ci, case
from labels import verify, assign, label
from collections import Counter

class Pilot(unittest.TestCase):
    def test_graph(self):
        v=diffuse([1.,0.,0.],[{1},{0},set()])
        self.assertAlmostEqual(sum(v),1.)
        self.assertTrue(v[0]>v[1]>v[2]==0)
        self.assertEqual(diffuse([1.,0.],[set(),set()]),[1.,0.])
    def test_query(self):
        q,fr=block('--- A::test\nExample\n at com.google.gson.F.m(F.java:4)\n at junit.X.y(X.java:3)\n--- B::next\nOther')
        self.assertEqual(fr,[('com.google.gson.F','m',4)])
        self.assertNotIn('junit.',q);self.assertNotIn('next',q)
        s=bm25('parse', [Counter(tokens(s)) for s in ['parseLiteral','other']])
        self.assertGreater(s[0],s[1])
    def test_mapping(self):
        ms=[dict(lo=1,hi=9,symbol='a'),dict(lo=3,hi=5,symbol='b')]
        self.assertEqual(assign(ms,dict(old=3,n=0,removed=[])),{'b'})
        self.assertEqual(assign(ms,dict(old=5,n=0,removed=[])),set())
        self.assertEqual(assign(ms,dict(old=2,n=2,removed=[2,3])),{'a','b'})
    def test_intervals(self):
        self.assertAlmostEqual(upper(0,10),1-.0125**.1)
        self.assertEqual(ci(0,0,10),[-35.4805,35.4805])
        self.assertEqual(paired([dict(text=2,graph=1)],1)['delta_pp'],100)
        self.assertIsNone(paired([],1))
    def test_seal_and_alignment(self):
        verify()
        for i in range(1,11):
            self.assertEqual(score(i)[0],read(f'predictions/{i}.json'))
            self.assertEqual(label(i),read(f'gold/{i}/targets.json'))
            self.assertEqual(case(i),read('results.json')['observations'][i-1])
    def test_log_and_denominators(self):
        r=read('results.json')
        self.assertEqual(r['coverage']['archive']['count'],10)
        self.assertEqual(r['coverage']['strict']['count'],0)
        self.assertEqual(r['coverage']['replay_type']['count'],10)
        self.assertEqual([r['paired']['archive'][k]['both'] for k in ('1','5','10')],[2,4,5])
        self.assertEqual(r['paired']['archive']['10']['neither'],5)
        self.assertEqual([v['id'] for v in r['observations'] if not v['blobs_ok']],[4])
    def test_sources(self):
        from acquire import sha,get
        with open('inputs.csv') as f: rows=list(csv.DictReader(f))
        self.assertEqual(len(rows),43)
        for row in rows:
            self.assertEqual(sha(get(row["url"],row["phase"],row["key"])),row["sha256"])
            self.assertEqual(sha((Path('cache')/row['phase']/row['key']).read_bytes()),row['sha256'])
