"""Check the scientific invariants of the frozen graph controls."""

from collections import Counter
import unittest

from research.graph_controls import (
    PERMUTATION_SEEDS, marginal_votes, normalized_edge_votes,
    normalized_marginal_votes, observation_status, relabel_edges,
    relabel_votes, target_mapping,
)


class GraphControlTests(unittest.TestCase):
    def setUp(self):
        self.windows = [
            Counter({('a', 'x'): 8, ('a', 'y'): 2, ('b', 'x'): 2, ('b', 'y'): 8}),
            Counter({('a', 'x'): 2, ('a', 'y'): 8, ('b', 'x'): 8, ('b', 'y'): 2}),
        ]
        self.names = ('a', 'b', 'x', 'y')

    def test_edges_can_change_when_every_marginal_is_fixed(self):
        self.assertEqual(marginal_votes(self.windows), {})
        self.assertEqual(normalized_marginal_votes(self.windows), {})
        self.assertEqual(normalized_edge_votes(self.windows), {'x': 0.6, 'y': 0.6})

    def test_uniform_volume_shift_has_no_normalized_signal(self):
        before = self.windows[0]
        after = Counter({edge: count * 7 for edge, count in before.items()})
        self.assertEqual(normalized_edge_votes([before, after]), {})
        self.assertEqual(normalized_marginal_votes([before, after]), {})
        self.assertEqual(set(marginal_votes([before, after])), {'x', 'y'})

    def test_separate_window_scaling_preserves_normalized_votes(self):
        scaled = [Counter({edge: count * factor for edge, count in window.items()})
                  for window, factor in zip(self.windows, (3, 11))]
        self.assertEqual(normalized_edge_votes(self.windows), normalized_edge_votes(scaled))
        self.assertEqual(normalized_marginal_votes(self.windows),
                         normalized_marginal_votes(scaled))

    def test_caller_scaling_changes_global_mix_but_not_edge_mix(self):
        before = self.windows[0]
        after = Counter({edge: count * (3 if edge[0] == 'a' else 1)
                         for edge, count in before.items()})
        self.assertEqual(normalized_edge_votes([before, after]), {})
        self.assertTrue(normalized_marginal_votes([before, after]))

    def test_unverified_empty_windows_create_no_votes(self):
        for windows in ([Counter(), self.windows[0]], [self.windows[0], Counter()],
                        [None, self.windows[0]], [Counter(), Counter()]):
            self.assertEqual(observation_status(windows)['status'], 'NOT_EVALUABLE')
            for scorer in (marginal_votes, normalized_marginal_votes, normalized_edge_votes):
                self.assertEqual(scorer(windows), {})

    def test_verified_zero_counts_differ_from_missing_observation(self):
        windows = [Counter({('a', 'x'): 9}), Counter()]
        self.assertEqual(marginal_votes(windows, observed=(True, True)), {'x': 3.0})
        self.assertEqual(marginal_votes(windows, observed=(True, False)), {})
        self.assertEqual(marginal_votes([windows[0], None], observed=(True, True)), {})
        self.assertEqual(normalized_edge_votes(windows, observed=(True, True)), {})
        self.assertEqual(normalized_marginal_votes(windows, observed=(True, True)), {})

    def test_disappearing_target_needs_a_supported_caller(self):
        windows = [Counter({('a', 'x'): 4, ('a', 'y'): 4, ('b', 'z'): 4}),
                   Counter({('a', 'y'): 8})]
        self.assertEqual(normalized_edge_votes(windows), {'x': 0.25, 'y': 0.25})
        self.assertNotIn('z', normalized_edge_votes(windows))

    def test_exact_ties_do_not_depend_on_counter_order(self):
        left = Counter({('a', 'x'): 1, ('a', 'y'): 3, ('b', 'x'): 1, ('b', 'y'): 2})
        right = Counter({('a', 'x'): 3, ('a', 'y'): 1, ('b', 'x'): 2, ('b', 'y'): 1})
        reverse = [Counter(dict(reversed(list(window.items())))) for window in (left, right)]
        expected = normalized_edge_votes([left, right])
        self.assertEqual(expected['x'], expected['y'])
        self.assertEqual(expected, normalized_edge_votes(reverse))

    def test_relabeling_preserves_structure_and_uses_one_mapping(self):
        self.assertEqual(len(PERMUTATION_SEEDS), 20)
        for seed in PERMUTATION_SEEDS:
            mapping = target_mapping(self.names, seed)
            self.assertEqual(set(mapping), set(mapping.values()))
            self.assertEqual(mapping, target_mapping(reversed(self.names), seed))
            changed = relabel_edges(self.windows, self.names, seed)
            for before, after in zip(self.windows, changed):
                self.assertEqual(sorted(before.values()), sorted(after.values()))
                outgoing = lambda w: {s: sum(v for (c, _), v in w.items() if c == s)
                                      for s in self.names}
                incoming = lambda w: sorted(sum(v for (_, t), v in w.items() if t == s)
                                            for s in self.names)
                self.assertEqual(outgoing(before), outgoing(after))
                self.assertEqual(incoming(before), incoming(after))
                for (caller, target), count in before.items():
                    self.assertEqual(after[caller, mapping[target]], count)
            self.assertEqual(normalized_edge_votes(changed),
                             relabel_votes(normalized_edge_votes(self.windows), self.names, seed))

    def test_relabeling_does_not_create_evidence_or_modify_inputs(self):
        snapshot = [window.copy() for window in self.windows]
        for seed in PERMUTATION_SEEDS:
            self.assertEqual(relabel_votes({}, self.names, seed), {})
            self.assertEqual(relabel_edges([Counter(), Counter()], self.names, seed),
                             [Counter(), Counter()])
            relabel_edges(self.windows, self.names, seed)
        self.assertEqual(self.windows, snapshot)

    def test_relabeling_requires_a_fixed_complete_service_set(self):
        with self.assertRaises(ValueError):
            relabel_votes({'unknown': 1}, self.names, 0)
        with self.assertRaises(ValueError):
            relabel_edges(self.windows, ('a', 'x', 'y'), 0)

    def test_invalid_counts_do_not_become_evidence(self):
        for count in (-1, 0.5):
            with self.assertRaises(ValueError):
                marginal_votes([Counter({('a', 'x'): count}), self.windows[0]])


if __name__ == '__main__':
    unittest.main()
