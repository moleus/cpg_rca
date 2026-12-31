"""Synthetic checks of logic plus regression tests against pinned public evidence."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import audit
from inputs import HERE, read


class Logic(unittest.TestCase):
    def test_stage_does_not_infer_membership_from_a_miss(self):
        self.assertEqual(audit.stage(None, False), 'unknown')
        self.assertEqual(audit.stage(False, False), 'universe_absent')
        self.assertEqual(audit.stage(True, False), 'ranking_failure')
        with self.assertRaises(ValueError):
            audit.stage(False, True)

    def test_structural_misses_nested_in_neither(self):
        m = audit.matrix('fixture', 10, 'all', 'T', 'G', 7, 5, 1, 2, 1)
        self.assertEqual(m['both_miss_absent'], 2)
        self.assertEqual(m['both_miss_covered'], 1)
        self.assertEqual(m['alternative_ranking_miss'], 3)
        self.assertEqual(m['baseline_ranking_miss'], 2)
        with self.assertRaises(ValueError):
            audit.matrix('fixture', 10, 'all', 'T', 'G', 7, 3, 1, 2, 1)

    def test_route_uses_match_types(self):
        self.assertEqual(audit.route({'class', 'file'}), 'BM25')
        self.assertEqual(audit.route(set()), 'BM25')
        for s in ('symbol', 'file_line', 'diagnostic', 'stack'):
            self.assertEqual(audit.route({s}), 'CF_anchor_cap')

    def test_boundary_and_censoring(self):
        r = audit.case('fixture', 1, 'sample', 'anchor', [], 10, '>50', 'n/a')
        self.assertEqual((r['baseline_10'], r['alternative_10']), ('hit', 'ranking_failure'))
        self.assertEqual(r['query_insufficient'], 'unknown')
        self.assertEqual(r['label_ambiguous'], 'unknown')

    def test_bad_cache_fails_closed(self):
        with TemporaryDirectory() as root:
            path = Path(root) / 'A'
            path.mkdir()
            (path / 'results.json').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'SHA-256 mismatch'):
                read(Path(root))


class PublicEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read(Path(os.environ['P_CACHE']))
        cls.cases, cls.cross, cls.report = audit.analyze(cls.data)

    def test_only_actual_rows_no_fabricated_calcite_cases(self):
        self.assertEqual(len(self.cases), 64)
        self.assertEqual(self.report['synthetic_rows_used'], 0)
        self.assertEqual(self.report['D']['per_case_rows'], 0)
        self.assertEqual(self.report['inter_rater_agreement'], 'unknown')
        self.assertEqual({r['cohort'] for r in self.cases},
                         {'A_archive', 'B_initial', 'B_replication'})
        self.assertEqual(self.report['A_archive']['historical_n'], 0)
        self.assertEqual(self.report['A_archive']['worse_rank_on_graph_miss'], 5)

    def test_ledger_conservation(self):
        for r in self.cross:
            self.assertEqual(r['n'], sum(r[key] for key in
                ('both_hit', 'baseline_only', 'alternative_only',
                 'both_miss_covered', 'both_miss_absent')))
            self.assertEqual(r['n'] - r['both_hit'] - r['alternative_only'],
                             r['alternative_ranking_miss'] + r['both_miss_absent'])

    def test_b_residuals_and_gate(self):
        for name, unchanged, outside, top10, top50 in (
                ('B_initial', 5, 6, 31, 34), ('B_replication', 3, 3, 10, 10)):
            r = self.report[name]
            self.assertEqual(r['same_set_as_baseline_on_miss_50'], unchanged)
            self.assertEqual(r['primary_miss_50'], outside)
            self.assertEqual(r['policies']['gated']['at10'], top10)
            self.assertEqual(r['policies']['gated']['at50'], top50)
            self.assertTrue(all(x['alternative_50'] == 'ranking_failure'
                                for x in self.cases if x['cohort'] == name and
                                x['alternative_rank'] == '>50'))

    def test_m5_intersections_and_partial_identification(self):
        d = self.report['D']
        self.assertEqual(d['M5_covered_TDG_hit_bits'],
                         {'000': 10, '001': 2, '010': 1, '011': 0,
                          '100': 2, '101': 1, '110': 1, '111': 6})
        self.assertEqual(d['M5_covered_all_three_miss_target_within_two_bounds'],
                         {'lower': 6, 'upper': 7})
        b = d['M7_G_hits_on_newly_covered_bounds']
        self.assertEqual(sum(f['upper'] for f in b.values()), 1)
        self.assertEqual(sum(f['newly_covered'] for f in b.values()), 2)

    def test_missing_triple_rejected(self):
        end, = [e for e in json.loads(self.data['D/results/summary.json'])['mask5']['endpoints']
                if e['k'] == 10]
        with self.assertRaisesRegex(ValueError, 'M5 reversals'):
            audit.three_way(end, 8, self.data['D/README.md'].replace('4→5→25', ''))

    def test_recomputed_artifacts_match(self):
        with TemporaryDirectory() as root:
            out = Path(root)
            audit.save(out, audit.analyze(self.data))
            for name in ('cases.csv', 'audit.json', 'cross.csv'):
                self.assertEqual((out / name).read_bytes(), (HERE / 'results' / name).read_bytes())


if __name__ == '__main__':
    unittest.main()
