"""Local invariants independent of source downloads."""
import csv
from itertools import combinations
from pathlib import Path
import unittest

from verify import feasible_net


class IndexChecks(unittest.TestCase):
    def test_bounds_exhaustive_small_cohorts(self):
        for n in range(1, 10):
            for wins in range(n+1):
                for losses in range(n-wins+1):
                    p = dict(n=n, wins=wins, losses=losses)
                    values = [1]*wins + [-1]*losses + [0]*(n-wins-losses)
                    for size in range(1, n+1):
                        nets = list(map(sum, combinations(values, size)))
                        self.assertEqual(feasible_net(p, size), [min(nets), max(nets)])

    def test_unique_and_complete_paired_tables(self):
        seen = set()
        with Path(__file__).with_name("paired.csv").open(newline="") as stream:
            for r in csv.DictReader(stream):
                key = tuple(r[k] for k in ("group", "baseline", "alternative", "k"))
                self.assertNotIn(key, seen)
                seen.add(key)
                b, w, l, m = map(int, (r[k] for k in ("both", "wins", "losses", "neither")))
                self.assertEqual(int(r["n"]), b+w+l+m)
                self.assertEqual(int(r["baseline_hits"]), b+l)
                self.assertEqual(int(r["alternative_hits"]), b+w)
                self.assertAlmostEqual(float(r["delta_pp"]), 100*(w-l)/(b+w+l+m), places=5)
        self.assertEqual(len(seen), 125)


if __name__ == "__main__":
    unittest.main()
