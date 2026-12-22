"""Cross-check the independent rank counter, eligibility and uncertainty calculations."""
import unittest

import numpy as np

from whole.audit_drift76 import compare
from whole.drift76 import reorder, signals
from whole.test_drift76 import row
from whole.witness76 import reconstruct, via_counts


class WitnessTests(unittest.TestCase):
    def test_tied_tiers_and_small_pools(self):
        random = np.random.default_rng(76)
        for size in (1, 5, 6, 7, 9, 10, 11, 64, 4096):
            for _ in range(10):
                scores = random.integers(0, size, size)
                base = np.bincount(scores).cumsum()[scores].astype("<i4")
                marks = random.integers(0, 3, size, dtype="u1")
                actual = via_counts(base, marks)
                np.testing.assert_array_equal(actual, reorder(base, marks))
                np.testing.assert_array_equal(actual[base <= 6], base[base <= 6])

    def test_same_file_and_observed_block_transfer(self):
        raw = b"class A { static class Reader {\nvoid read() {}\n} }"
        names = {("Frame", "Reader", "read")}
        src = {"Frame.java": raw, "Other.java": raw}
        for rows, reason in (([row(1, "Frame")], "sameStem"),
                             ([row(1, "Other", "1")], "observed"),
                             ([row(1, "Other"), row(2, "Frame", "1")], "ambiguous"),
                             ([row(1, "Other")], "uniqueMoved")):
            marks, _, stats, _, _, _ = reconstruct(rows, len(rows), src, set(), names)
            self.assertEqual(stats[reason], 1)
            self.assertEqual(marks["owner"].sum(), int(reason == "uniqueMoved"))
            self.assertEqual(marks["method"].sum(), int(reason in ("ambiguous", "uniqueMoved")))

    def test_odd_rotation_agreement_and_exclusions(self):
        raw = b"class A { static class Reader {\nvoid read() { byte[] q = (byte[]) x; }\n} }"
        src = {"A.java":raw, "B.java":raw.replace(b"Reader", b"Writer")}
        rows = [row(1, "A"), row(2, "B"), row(3, "B"), row(4, "B", "1"), row(5, "B", prod="0")]
        args = (rows, len(rows), src, {"bytes"}, {("Frame", "Reader", "read")})
        m, bits, _, _, valid, bad = reconstruct(*args)
        reference, expected, count, invalid = signals(*args)
        self.assertEqual((valid, bad), (3, 0))
        self.assertEqual((valid, bad), (count, invalid))
        self.assertEqual(m["joint"].tolist(), [2,1,1,0,0])
        self.assertEqual(m["rotate"].tolist(), [1,2,1,0,0])
        self.assertEqual(bits.tolist(), expected.tolist())
        for arm in m:
            np.testing.assert_array_equal(m[arm], reference[arm])

    def test_family_block(self):
        cases = {str(i):dict(repo=repo, a=11, b=7) for i, repo in enumerate(("maven-a", "maven-b", "test"))}
        result = compare(cases, cases, "a", "b")
        self.assertEqual((result["pReport"], result["pRepo"], result["pFamily"]), ("0.25","0.25","0.5"))


if __name__ == "__main__":
    unittest.main()
