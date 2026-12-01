import unittest
from research.fsm_transfer.replay import dominant_rivals


class VoteBound(unittest.TestCase):
    def test_strict_winner_tie_tradeoff_and_missing(self):
        channels = [{'a': 4, 'b': 4, 'c': 1, 'missing': 0}, {'c': 2, 'b': 1, 'a': 1}, {'d': 1}]
        self.assertEqual(dominant_rivals(channels),
                         {'a': ['b'], 'b': ['a'], 'c': [], 'd': []})
