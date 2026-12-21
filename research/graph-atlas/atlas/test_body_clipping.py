"""Check that each simulated loss yields exactly the ordinary single-view projection."""

import unittest

import numpy as np

from whole import body_signal as bs

from .body_clipping import inputs, project


class ClippingTests(unittest.TestCase):
    def test_equal_to_reprojecting(self):
        raw = {
            "A.java": b"class A {\nvoid doIt() { userMap = broken; }\nvoid read() { return users; }\n}\n",
            "B.java": b"class B {\nvoid run() { putOrder(orders); }\n}\n",
        }
        rows = [
            ["x", "1", "A.java:2-2 doIt"],
            ["x", "2", "A.java:3-3 read"],
            ["x", "3", "B.java:2-2 run"],
            ["x", "u1", "A.java:1-3 doIt"],
        ]
        for obs in [
            (
                ["orders", "users"],
                ["broken"],
                ["pkg.A.doIt(A.java:2)", "pkg.B.run(B.java:2)"],
            ),
            ([], [], ["pkg.Unknown.read(NoFile.java:2)"]),
            (["new error"], [], []),
            ([], [], []),
        ]:
            names, counts, values = project(raw, rows, obs)
            self.assertEqual(names, tuple(inputs(*obs)))
            for i, sub in enumerate(inputs(*obs).values()):
                _, score, stats = bs.projection(raw, rows, sub)
                np.testing.assert_array_equal(values[i], score.astype("<f4"))
                self.assertEqual(counts[i, 3], stats["point_lines"])
            self.assertFalse(values[-1].any())
            self.assertFalse(values[:, 3].any())
