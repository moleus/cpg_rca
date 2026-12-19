import unittest

from inference import binomial, paired, signflip


class StatisticalChecks(unittest.TestCase):
    def test_tied_and_discordant(self):
        self.assertEqual(binomial(1, 1), 1)
        self.assertEqual(binomial(8, 0), 2 / 256)
        self.assertEqual(signflip([1, 1, 1, 1, 0, 0]), 2 / 16)
        self.assertEqual(signflip([4, -4, 0]), 1)

    def test_cluster(self):
        data = [("A", 0, 1)] * 10 + [("B", 1, 0)]
        a = paired(data, 1000)
        self.assertAlmostEqual(a["delta"], 9 / 11)
        self.assertAlmostEqual(a["macro"], 0)
        self.assertEqual(a["omit_min"], -1)
        self.assertEqual(a["omit_max"], 1)
        self.assertEqual(a["p_project"], 1)
        self.assertLess(a["p_pair"], 0.05)
        self.assertEqual(a, paired(data, 1000))
