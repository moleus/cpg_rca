"""No network, no upstream code. Small controls and checks on the published aggregates."""
import itertools
import json
import unittest
from pathlib import Path

from analyze import (Pair, b_rank, cluster, decode, describe, effort, grouped_arm,
                     j_rank, partition, quantiles)


class Controls(unittest.TestCase):
    def test_planted_saving_and_recovery(self):
        rows = [Pair('x', 5, 2, 10), Pair('x', None, 4, 10), Pair('x', None, None, 10)]
        d = describe(rows, 10)
        self.assertEqual(d['cells'], [1, 0, 1, 1])
        self.assertEqual(d['saved_mean'], 3)
        self.assertEqual(d['saved_totals_both_baseOnly_altOnly'], [3, 0, 6])
        self.assertEqual(d['rank_q'][0], [None]*4)
        self.assertEqual(d['rank_q'][1], [4, None, None, None])
        self.assertEqual(d['both_hit']['saved']['mean'], 3)

    def test_negative_control_and_harm(self):
        same = [Pair('p', v, v, 5) for v in (1, 4, None)]
        self.assertEqual(describe(same, 5)['saved_mean'], 0)
        harm = effort([(2, 4), (3, None)], 5)
        self.assertEqual(harm['saved_mean'], -2)
        self.assertEqual(harm['hit_delta_pp'], -50)

    def test_exchange_and_last_slot(self):
        d = effort([(None, 5), (1, None)], 5)
        self.assertEqual(d['cells'], [0, 1, 1, 0])
        self.assertEqual(d['hit_delta_pp'], 0)
        self.assertEqual(d['saved_mean'], -2)
        self.assertEqual(d['prefer_alt_base_tied_bothHit_bothMiss'], [1, 1, 0, 0])
        self.assertEqual(effort([(None, 5)], 5)['saved_mean'], 0)

    def test_no_events(self):
        d = describe([Pair('p', None, None, 50)], 50)
        self.assertEqual(d['restricted_means'], [50, 50])
        self.assertEqual(d['mean_if_hit'], [None, None])
        self.assertIsNone(d['both_hit']['saved']['mean'])
        self.assertEqual(d['rank_q'], [[None]*4]*2)
        self.assertEqual(quantiles([1, 4], 4), [4, None, None, None])

    def test_budget_and_encoding(self):
        self.assertIsNone(decode(51))
        self.assertEqual(decode(50), 50)
        self.assertEqual(Pair('p', 51, 52, 616).at(51), (51, None))
        with self.assertRaises(ValueError):
            Pair('p', None, 1, 50).at(51)
        for value in (0, 52, ''):
            with self.assertRaises(ValueError):
                decode(value)
        with self.assertRaises(ValueError):
            b_rank(dict(n_gold=1, n_methods=50, T_targets=1, T_first=51), 'T')

    def test_multi_target(self):
        row = dict(methods=100, targets=3, arm='51 12 4')
        self.assertEqual(j_rank(row, 'arm'), 4)
        self.assertIsNone(j_rank(row, 'arm', True))
        row['arm'] = '8 12 4'
        self.assertEqual(j_rank(row, 'arm', True), 12)

    def test_rmst_equals_discrete_area(self):
        for x, y in itertools.product((None, 1, 2, 3, 4), repeat=2):
            pair = Pair('p', x, y, 4)
            area = 0
            for k in range(1, 4):
                _, l, w, _ = partition([pair.at(k)])
                area += w-l
            self.assertEqual(effort([pair.at(4)], 4)['saved_mean'], area)

    def test_whole_projects_and_weighting(self):
        rows = [Pair('a', 5, 1, 5)]*30 + [Pair(p, 1, 5, 5) for p in 'bcde']
        result = cluster(rows, 5)
        self.assertEqual(result['projects'], 5)
        self.assertEqual(result['bootstrap95'][0][0], -4)
        self.assertGreater(result['bootstrap95'][0][1], 3.8)
        self.assertEqual(result['leave_one_project_out_range'][0], [-4, 108/33])
        self.assertIsNone(cluster(rows[:-1], 5)['bootstrap95'])
        self.assertEqual(cluster(rows[::-1], 5), result)

    def test_grouped_envelope(self):
        # One known late hit, one in [2,5], one at 1, one absent from pool.
        arm = grouped_arm([1, 2, 3], 4, 3, [8])
        self.assertEqual(arm['hit_sum_bounds'], [11, 14])
        self.assertEqual(arm['full']['restricted_mean_bounds'], [21/4, 24/4])
        self.assertEqual(arm['pool_present']['rank_q_bounds'][0], (2, 5))
        with self.assertRaises(ValueError):
            grouped_arm([0, 1, 1], 2, 1, [1])


class Published(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stats = json.loads(Path(__file__).with_name('stats.json').read_text())

    def test_exact_panels(self):
        expected = {'A': (7, 0, 0, 3, -21), 'B': (33, 0, 2, 6, 106),
                    'B_rep': (10, 0, 0, 3, 1), 'J_confirmed': (24, 0, 0, 4, 25),
                    'J_proposal': (24, 0, 0, 6, 50)}
        for name, panel in self.stats['paired'].items():
            cap = panel['caps']['50']
            self.assertEqual((*cap['cells'], sum(cap['saved_totals_both_baseOnly_altOnly'])),
                             expected[name])
            for k, d in panel['caps'].items():
                self.assertEqual(sum(d['cells']), d['n'])
                for side, hist in enumerate(d['hit_distributions']):
                    counts = hist['frequency']
                    self.assertTrue(all(1 <= int(v) <= int(k) for v in counts))
                    total = sum(int(v)*m for v, m in counts.items())
                    total += int(k)*(d['n'] - sum(counts.values()))
                    self.assertAlmostEqual(total/d['n'], d['restricted_means'][side], 6)

    def test_partial_and_label_sensitivity(self):
        graph = self.stats['graph_grouped_cap_10']
        self.assertEqual(graph['D_M5']['G-T']['saved_total_bounds'], [-17, 11])
        self.assertEqual(graph['N_M5']['G-D']['saved_total_bounds'], [-25, 1])
        self.assertEqual(graph['D_M5']['G-T']['both_miss_pool_present_10'], 11)
        q = self.stats['Q_sensitivity_cap_50_except_A']
        self.assertEqual(q['exclude_both']['instead_keep_n_unknown_labels']
                         ['hit_delta_count_bounds'], [-2, 2])


if __name__ == '__main__':
    unittest.main()
