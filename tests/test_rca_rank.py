from itertools import permutations
import unittest

from eval.rca_rank import SIGNALS, fuse, log_scores, profiles, rank_bounds, ranked


class RankTests(unittest.TestCase):
    def test_stack_can_propose_unmatched_service_with_zero_literal_error_hits(self):
        before = [("frontend", "ok", 100), ("db", "query", 100)]
        after = [("frontend", "request failed", 50),
                 ("db", 'Traceback:\n  File "query.py", line 7, in read\nKeyError', 12)]
        rows = profiles(before, after)
        scores = log_scores(rows)
        self.assertEqual(scores["stack_change"], {"frontend": 0, "db": 12})
        self.assertIn("db", fuse(scores[s] for s in SIGNALS))

    def test_baseline_stack_and_volatile_values_do_not_look_new(self):
        before = [("db", 'request 123 failed\n  at db.read(Query.java:42)', 3)]
        after = [("db", 'request 456 failed\n  at db.read(Query.java:42)', 3)]
        self.assertEqual(fuse(log_scores(profiles(before, after)).values()), {"db": 1 / 61})
        self.assertEqual(profiles(before, after)["db"]["novel_errors"], 0)

    def test_silence_requires_baseline_support_and_does_not_drop_service(self):
        rows = profiles([("large", "ok", 100), ("small", "ok", 1)], [])
        self.assertEqual(log_scores(rows)["volume_drop"], {"large": 1, "small": 0})

    def test_fusion_is_invariant_to_channel_order(self):
        # a ranks (1, 7, 2), while b ranks (7, 2, 1).
        channels = [{service: 7 - pos for pos, service in enumerate(order)}
                    for order in ("acdefgb", "cbdefga", "bacdefg")]
        expected = fuse(channels)
        self.assertEqual(expected["a"], expected["b"])
        for order in permutations(channels):
            self.assertEqual(fuse(order), expected)

    def test_ties_and_absent_evidence(self):
        fused = fuse([{"b": 3, "a": 3, "c": 2, "d": 0}])
        self.assertEqual(ranked(fused)[0]["services"], ["a", "b"])
        self.assertEqual(rank_bounds(fused, "a"), (1, 2))
        self.assertIsNone(rank_bounds(fused, "d"))


if __name__ == "__main__":
    unittest.main()
