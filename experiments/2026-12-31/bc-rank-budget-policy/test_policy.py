"""Independent checks on pinned data plus adversarial changes to validation labels."""
import csv
import io
import sqlite3
import statistics
import unittest

import numpy as np

import grouped
import inputs
import policy


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = inputs.read_inputs()
        cls.ranks, cls.seen, cls.labels = inputs.unpack(cls.data)
        cls.out = policy.analyse(cls.ranks, cls.seen, cls.labels)

    def test_exact_cost_and_boundaries(self):
        r = np.array([0, 1, 3, 4, 51])
        h, c = policy.score(r, 3)
        np.testing.assert_array_equal(h, [0, 1, 1, 0, 0])
        np.testing.assert_array_equal(c, [3, 1, 3, 3, 3])
        np.testing.assert_array_equal(policy.loss(h, c), [23, 1, 3, 23, 23])
        for r in self.ranks.values():
            for b in policy.BUDGETS:
                # The j-th slot is paid iff no target has appeared before j.
                expected = sum(((r == 0) | (r >= j)).sum() for j in range(1, b+1))
                self.assertEqual(policy.score(r, b)[1].sum(), expected)

    def test_no_duplicates_missing_or_inconsistent_blanks(self):
        file = 'results/ranks-sealed-prose.csv.gz'
        rows = self.data[file].splitlines(keepends=True)
        for text, why in [(self.data[file]+rows[1], 'Duplicate'), (''.join(rows[:-1]), 'Missing')]:
            with self.assertRaisesRegex(ValueError, why):
                inputs.unpack({**self.data, file: text})
        k = next(i for i, line in enumerate(rows) if line.rstrip().endswith(','))
        rows[k] = rows[k].rstrip() + '2\n'
        with self.assertRaisesRegex(ValueError, 'Blank mismatch'):
            inputs.unpack({**self.data, file: ''.join(rows)})

    def test_sql_reference(self):
        # Independent join, conditional rule, null handling and cost cap for every budget row.
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.execute('CREATE TABLE ranks(k TEXT, a TEXT, r INT, PRIMARY KEY(k,a))')
        db.execute('CREATE TABLE observed(k TEXT PRIMARY KEY)')
        for k in inputs.SAMPLES:
            db.executemany('INSERT INTO observed VALUES (?)', ((s,) for s in self.data[k].split()))
        for file in self.data:
            if file.endswith('.csv.gz'):
                rows = csv.DictReader(io.StringIO(self.data[file]))
                db.executemany('INSERT INTO ranks VALUES (?,?,?)',
                               ((x['case'], x['variant'], x['rank'] or None) for x in rows))
        db.execute('CREATE INDEX by_arm ON ranks(a)')
        scope = {'all': '1', 'observed': 'obs', 'unobserved': 'NOT obs',
                 'available': 'r IS NOT NULL'}
        for row in self.out['budgets']:
            b, p = row['budget'], row['policy']
            a, z = inputs.ARMS[row['mode']]
            if p != 'gate':
                a = z = {'flat': a, 'full': z}.get(p, p)
            query = """
                WITH ranked AS (
                    SELECT o.k IS NOT NULL AS obs,
                           CASE WHEN o.k IS NULL THEN f.r ELSE g.r END AS r
                    FROM ranks f JOIN ranks g ON f.k=g.k LEFT JOIN observed o ON f.k=o.k
                    WHERE f.a=? AND g.a=?)
                SELECT count(*),sum(r<=?),sum(r IS NULL),sum(r>?),
                       sum(min(coalesce(r,?),?)) FROM ranked WHERE """ + scope[row['scope']]
            result = db.execute(query, (a, z, b, b, b, b)).fetchone()
            for field, value in zip(('n', 'hits', 'blank', 'beyond_budget', 'paid'), result):
                self.assertEqual(row[field], value)
            self.assertEqual(row['paid'], row['paid_hits']+row['paid_blank']+row['paid_beyond'])

    def test_contrasts(self):
        rows = {(r['mode'], r['budget'], r['scope'], r['policy']): r for r in self.out['budgets']}
        for pair in self.out['paired']:
            k = pair['mode'], pair['budget'], pair['scope']
            a, z = (rows[k+(pair[side],)] for side in ('base', 'other'))
            dh, dc = z['hits']-a['hits'], z['paid']-a['paid']
            self.assertEqual(dh, pair['wins']-pair['losses'])
            metric = pair['metric']
            if metric == 'hit_pp':
                expected = dh*100
            elif metric == 'paid':
                expected = dc
            else:
                expected = dc - int(metric[4:])*dh
            self.assertAlmostEqual(expected/pair['n'], pair['delta'])
            self.assertEqual(pair['groups'], sum(pair[k] for k in ('positive', 'negative', 'zero')))
        for row in self.out['compute']:
            count = rows[row['mode'], row['budget'], row['scope'], row['base']]['n']
            self.assertAlmostEqual(row['loss_delta']*count + row['q_boundary']*row['extra_full'], 0)
        for row in self.out['extensions']:
            a, z = (rows[row['mode'], row[k], 'all', row['policy']] for k in ('previous', 'budget'))
            self.assertEqual(row['new_hits'], z['hits']-a['hits'])
            self.assertEqual(row['extra_paid'], z['paid']-a['paid'])

    def test_group_intervals(self):
        # Direct resampling by index instead of group multiplicity matrices.
        r = self.ranks
        gate = np.where(self.seen, r['full'], r['flat'])
        def direct(x):
            return np.where((x > 0) & (x <= 20), x, 40)
        for split, labels in self.labels.items():
            names, n = np.unique(labels, return_counts=True)
            g = len(n)
            idx = np.random.default_rng(20261231).integers(g, size=(10000, g))
            for base in ('flat', 'full'):
                d = direct(gate)-direct(r[base])
                sums = np.array([d[labels == k].sum() for k in names])
                simulations = sums[idx].sum(1)/n[idx].sum(1)
                row, = [v for v in self.out['paired'] if v['split'] == split and
                        v['mode'] == 'beyond' and v['scope'] == 'all' and v['budget'] == 20
                        and v['base'] == base and v['other'] == 'gate' and v['metric'] == 'loss20']
                np.testing.assert_allclose([row['low'], row['high']],
                                           np.percentile(simulations, [2.5, 97.5]))
                omissions = [d[labels != k].mean() for k in names]
                self.assertAlmostEqual(min(omissions), row['omit_min'])
                self.assertAlmostEqual(max(omissions), row['omit_max'])

    def test_calibration(self):
        h = {p: policy.score(self.ranks[p], 20)[0] for p in ('flat', 'full')}
        for labels in self.labels.values():
            for v in grouped.calibrate(labels, self.seen, h):
                test = labels == v['group']
                actual = h[v['policy']]
                means = [actual[(~test) & (self.seen == flag)].mean() for flag in (False, True)]
                pred = np.array(means)[self.seen[test].astype(int)]
                self.assertAlmostEqual(100*pred.mean(), v['pred_pct'])
                self.assertAlmostEqual(np.mean((pred-actual[test])**2), v['brier'])

    def test_no_outer_leakage(self):
        f, g = (policy.loss(*policy.score(self.ranks[a], 20)) for a in ('flat', 'full'))
        for labels in self.labels.values():
            choices, folds = grouped.nested(labels, self.seen, f, g)
            for i, fold in enumerate(folds):
                held = labels == fold['group']
                # Replace every label in this group's loss table by extreme contrary evidence.
                ff = np.where(held, np.where(choices, 0, 10**6), f)
                gg = np.where(held, np.where(choices, 10**6, 0), g)
                new, selected = grouped.nested(labels, self.seen, ff, gg)
                self.assertEqual(fold, selected[i])
                np.testing.assert_array_equal(choices[held], new[held])

    def test_inner_exclusions_ties_support(self):
        n = np.ones((5, 2), int)
        gain = np.array([[10, -5], [10, -6], [10, -7], [10, -8], [-200, 200]])
        keep = np.arange(4)
        self.assertEqual(grouped.tune(gain, n, gain, keep), 1)
        self.assertEqual(grouped.tune(gain*0, n, gain*0, keep), 0)
        self.assertFalse(grouped.fit_rules(gain, keep[:1]).any())
        np.testing.assert_array_equal(grouped.fit_rules(gain, keep)[1], [True, False])

    def test_reference_nested_primary(self):
        # Rebuild outer and inner splits without the vectorized fitting routine.
        flat, full = (policy.loss(*policy.score(self.ranks[a], 20)) for a in ('flat', 'full'))
        for split, labels in self.labels.items():
            groups = sorted(set(labels))
            strata = {(k, s): (flat-full)[(labels == k) & (self.seen == s)]
                      for k in groups for s in (False, True)}

            def fit(training, s, threshold):
                v = [float(strata[k, s].mean()) for k in training if len(strata[k, s])]
                if len(v) < 2 or threshold == 'inf':
                    return 0
                margin = float(threshold)*statistics.stdev(v)/len(v)**.5
                return int(statistics.mean(v) > margin + 1e-12)

            for fold in self.out['selection']:
                if (fold['mode'], fold['budget'], fold['split']) != ('beyond', 20, split):
                    continue
                train = [k for k in groups if k != fold['group']]
                scores = {}
                for t in ('inf', '1.0', '0.5', '0.0'):
                    gains = []
                    for valid in train:
                        fit_on = [k for k in train if k != valid]
                        improvement = sum(fit(fit_on, s, t)*int(strata[valid, s].sum())
                                          for s in (False, True))
                        gains.append(improvement/sum(len(strata[valid, s]) for s in (False, True)))
                    scores[t] = sum(gains)
                best = next(t for t, score in scores.items() if score >= max(scores.values())-1e-12)
                self.assertEqual(fold['t'], best)
                self.assertEqual(fold['full_observed'], fit(train, True, best))
                self.assertEqual(fold['full_unobserved'], fit(train, False, best))

    def test_no_case_fields_exported(self):
        raw = self.data['results/ranks-sealed-prose.csv.gz']
        keys = {r['case'] for r in csv.DictReader(io.StringIO(raw))}
        for rows in self.out.values():
            fields = set(v for row in rows for v in row.values() if isinstance(v, str))
            self.assertTrue(keys.isdisjoint(fields))
            self.assertTrue({'case', 'key', 'rank'}.isdisjoint(rows[0]))

    def test_nested_totals(self):
        for row in self.out['nested']:
            folds = [v for v in self.out['selection']
                     if all(row[k] == v[k] for k in ('mode', 'budget', 'split'))]
            for k in ('hits', 'n', 'paid'):
                self.assertEqual(row[k], sum(v[k] for v in folds))
            for p in policy.POLICIES:
                k = 'loss20_vs_' + p
                self.assertAlmostEqual(row[k], sum(v[k]*v['n'] for v in folds)/row['n'])


if __name__ == '__main__':
    unittest.main()
