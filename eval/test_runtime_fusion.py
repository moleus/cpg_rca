"""Numerical ties must not award either service a unique first place."""
import unittest
from eval.runtime_fusion import inspect_frontier, rank_fusion, ranks


def lists(positions):
    # Add inert competitors so A and B have specified non-tied ranks in each detector.
    channels=[]
    for col,(first,second) in enumerate(positions):
        ranks_={"A":first,"B":second}
        ranks_.update({f"other-{col}-{i}":i for i in range(1,8) if i not in (first,second)})
        channels.append({s:8-i for s,i in ranks_.items()})
    return channels


class FusionTests(unittest.TestCase):
    def test_exact_equal_reciprocals(self):
        channels=lists([(1,7),(7,2),(2,1)])
        scores=rank_fusion(channels)
        self.assertEqual(scores["A"],scores["B"])
        self.assertEqual(ranks(scores,"A"),2)
        self.assertEqual(ranks(scores,"B"),2)

    def test_secondary_evidence_only_breaks_within_band(self):
        channels=[{"a":1.,"b":.8,"c":1.},{"b":99.,"c":8.},{}]
        scores=inspect_frontier(channels,0.)
        self.assertEqual(ranks(scores,"c"),1)
        self.assertEqual(ranks(scores,"b"),3)
