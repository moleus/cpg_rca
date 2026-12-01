import unittest
from research.fsm_transfer.replay import dominant_rivals


class VoteBound(unittest.TestCase):
    def test_strict_winner_tie_tradeoff_and_missing(self):
        channels = [{'a': 4, 'b': 4, 'c': 1, 'missing': 0}, {'c': 2, 'b': 1, 'a': 1}, {'d': 1}]
        self.assertEqual(dominant_rivals(channels),
                         {'a': ['b'], 'b': ['a'], 'c': [], 'd': []})

    def test_scaling_with_ties(self):
        from research.fsm_transfer.replay import alternatives
        rank, peak = alternatives([{'a':4, 'b':4, 'c':2}, {'c':1}])
        self.assertAlmostEqual(rank['c'], 4/3)
        self.assertEqual(peak, {'a':1, 'b':1, 'c':1})
