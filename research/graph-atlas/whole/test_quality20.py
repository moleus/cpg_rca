"""Synthetic reporting formats only."""
import unittest
from whole.quality20 import counts


class Quality(unittest.TestCase):
    def test_duplicates_and_fraction(self):
        x,=counts(["12:00:00.001 ERROR hi\n12:00:00,002 INFO ok\n12:00:00.002 INFO ok"])
        self.assertEqual([x[c] for c in ("accepted","distinct_ticks","distinct_time","same_second")],[3,2,1,2])

    def test_parser_loss(self):
        x,=counts(["ERROR: "+"x"*2100+"\nWARNING [a.b]: text\nordinary ERROR mention\n"+" "*190+"DEBUG: ok"])
        self.assertEqual([x[c] for c in ("severity_any","accepted","clipped","chars_lost","late_level","rejected_level_bracket","rejected_other")],[4,1,1,107,1,1,1])

    def test_stack_is_not_a_log(self):
        x,=counts(["at org.demo.C.f(C.java:8)\n ... 8 more\n\tat two.F.r(Unknown Source)\n\tat two.F.m(Native Method)"])
        self.assertEqual([x[c] for c in ("accepted","frame_records","elided_frames","unknown_source","native_method")],[0,1,8,1,1])
