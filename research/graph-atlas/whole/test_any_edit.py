import unittest

import choice
import numpy as np
from any_edit import groups, objective, residual
from scipy.optimize import check_grad


class ReportLoss(unittest.TestCase):
    def setUp(self):
        self.x = np.random.default_rng(42).normal(size=(31, 5))
        self.y = np.arange(len(self.x)) % 7 == 0
        self.beta = np.arange(5) * 0.125
        self.s = self.x @ self.beta

    def test_derivatives(self):
        for name in ("mass", "boundary"):
            for y in (self.y, np.arange(len(self.s)) == 1, ~self.y):

                def loss(b, y=y, name=name):
                    return objective(b, [(self.x, y)], name)[0]

                def grad(b, y=y, name=name):
                    return objective(b, [(self.x, y)], name)[1]

                self.assertLess(check_grad(loss, grad, self.beta), 1e-5)

    def test_invariance(self):
        for name in ("mass", "boundary"):
            base, grad = residual(self.s, self.y, name)
            self.assertAlmostEqual(grad.sum(), 0)
            changed, rev = residual(1000 + self.s[::-1], self.y[::-1], name)
            self.assertAlmostEqual(base, changed)
            np.testing.assert_allclose(grad, rev[::-1], atol=1e-10)
            other = self.y.copy()
            other[2] = True
            self.assertLessEqual(residual(self.s, other, name)[0], base)
            with self.assertRaises(ValueError):
                residual(self.s, np.zeros_like(other), name)

    def test_cutoff(self):
        y = np.arange(11) == 10
        scores = np.array([3.0] * 9 + [1.0, 1.0])
        self.assertEqual(choice.place(scores, y), 11)
        scores[-1] += 1e-7
        self.assertEqual(choice.place(scores, y), 10)
        rows = [
            {"repo": "a", "gold": "2", "initialized": 11, "trial": 10},
            {"repo": "a", "gold": "1", "initialized": 10, "trial": 11},
            {"repo": "b", "gold": "1", "initialized": 0, "trial": 0},
        ]
        all_cases = next(groups(rows, ["trial"]))
        for key in ("top10", "gains", "losses", "missing"):
            self.assertEqual(all_cases[key], 1)


if __name__ == "__main__":
    unittest.main()
