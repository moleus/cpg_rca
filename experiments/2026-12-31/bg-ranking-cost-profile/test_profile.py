"""Small independent checks on the published aggregates and input guards."""
import csv
import hashlib
import json
from pathlib import Path
import unittest

import bench
import summarize as agg

ROOT = Path(__file__).parent


class Profile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build = agg.read(ROOT / 'build.csv')
        cls.runs = agg.read(ROOT / 'runs.csv')
        cls.ids = json.loads((ROOT / 'identity.json').read_text())
        cls.table = agg.summarize(cls.build, cls.runs)

    def test_hash_guard(self):
        data = b'controlled'
        d = hashlib.sha256(data).hexdigest()
        self.assertEqual(bench.verify(data, d), data)
        with self.assertRaises(ValueError):
            bench.verify(data+b'.', d)

    def test_common_pool(self):
        hist = self.ids['mask_histogram']
        self.assertEqual(set(hist), {'1', '2', '3'})
        self.assertEqual(sum(hist.values()), sum(s['rows'] for s in self.ids['by_emitter'].values()))
        self.assertEqual(sum(s['n'] for s in self.ids['by_emitter'].values()), 16)
        for variant in ('flat', 'full'):
            self.assertEqual(self.ids['models'][variant]['trees'], [400] * 3)
        self.assertEqual(self.ids['models']['full']['width'] - self.ids['models']['flat']['width'], 62)

    def test_complete_pairs(self):
        self.assertEqual(len(self.runs), 204)
        self.assertEqual(len(self.table['summary.csv']), 34)
        for row in self.table['summary.csv']:
            group = [r for r in self.runs if all(r[k] == row[k] for k in ('mode','variant','batch'))]
            self.assertEqual(sorted(r['side'] for r in group), [0,0,0,1,1,1])
            self.assertEqual(sorted(r['rep'] for r in group), list(range(1,7)))

    def test_reject_incomplete(self):
        for bad in (self.runs[:-1], self.runs + [self.runs[0]],
                    [self.runs[0] | {'rank_ns': -1}] + self.runs[1:]):
            with self.assertRaises(ValueError):
                agg.validate(self.build, bad)

    def test_pairing(self):
        # Independent join by replicate. Median over signed differences, never over sorted arms.
        for r in self.table['delta.csv']:
            def arm(label):
                return {x['rep']: x['total_ns'] for x in self.runs
                        if f"{x['mode']}/{x['variant']}/{x['batch']}" == label}
            x, y = arm(r['first']), arm(r['second'])
            delta = sorted(y[i] - x[i] for i in x)
            self.assertAlmostEqual(r['total_ms'], (delta[2]+delta[3])/32e6)
            self.assertEqual(r['lower'], sum(d < 0 for d in delta))

    def test_amortization(self):
        for r in self.table['amortization.csv']:
            subset = [x for x in self.runs if all(x[k] == r[k] for k in ('mode','variant','batch'))]
            totals = sorted(x['total_ns'] * (r['requests']//16) + g['total_ns'] +
                            x['model_ns'] + x['warm_ns'] for x, g in zip(subset, self.build))
            self.assertAlmostEqual(r['resident_ms_each'], (totals[2]+totals[3])/2e6/r['requests'])

    def test_shipped_csv(self):
        for filename, rows in self.table.items():
            path = ROOT / filename
            self.assertEqual(agg.render(rows), path.read_bytes())
            with path.open() as h:
                self.assertEqual(len(list(csv.DictReader(h))), len(rows))


if __name__ == '__main__':
    unittest.main()
