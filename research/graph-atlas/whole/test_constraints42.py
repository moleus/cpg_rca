import unittest

import numpy as np

from whole.constraints42 import RULES, TESTS, evidence_vector, query, scores, strength
from whole.path_mass import worst


def row(i, line, production="1", role="0"):
    r = [""] * 25
    r[1], r[2], r[3], r[15] = str(i), f"S.java:{line}-{line} f", production, role
    return r


class Constraints(unittest.TestCase):
    def test_select(self):
        self.assertEqual(RULES.keys(), TESTS.keys())
        trials = [
            ("comparator", "Comparison method violates its general contract!",
             "int compare(A a, A b) { return (int) (a.n - b.n); }"),
            ("uri", "java.net.URISyntaxException", "return new URI(path);"),
            ("arguments", "ClassNotFoundException: --debug", 'String[] args = command.split(" ");'),
            ("property", 'Unrecognized field "part"', "public int getPart() {return u;}"),
            ("numeric", "Numeric value out of range", "return new BigDecimal(precision);"),
            ("buffer", "java.io.EOFException", "byte[] bytes = new byte[size]; stream.read(bytes);"),
            ("type", "foo.Full cannot be cast to foo.Part", "Part result = (Part) it.next();"),
        ]
        for category, message, body in trials:
            evidence = query(([], [message], []))
            self.assertEqual(evidence[0], (category,))
            self.assertGreaterEqual(strength(evidence, body), 3, category)
            self.assertEqual(strength(evidence, "return false;"), 0)
            self.assertEqual(query(([message], [], [])), evidence)
            self.assertEqual(query(([], [], [message]))[0], ())

    def test_population(self):
        obs = query(([], ["java.net.URISyntaxException"], []))
        src = {"S.java": b"return new URI(path);\r\nreturn false;\rreturn path;"}
        rows = [row(1, 1), row(2, 2), row(3, 1, role="1"), row(4, 1, "0"), row(5, 6), row("u1", 1)]
        original, control, invalid, valid = evidence_vector(rows, 5, src, obs)
        self.assertEqual((invalid, valid), (1, 3))
        self.assertEqual(original.tolist(), [3, 0, 3, 0, 0, 0])
        self.assertEqual(control.tolist(), [0, 3, 3, 0, 0, 0])
        self.assertRaises(KeyError, evidence_vector, rows, 5, {}, obs)
        self.assertRaises(ValueError, evidence_vector, rows, 6, src, obs)
        rows[0][0] = "label"
        self.assertRaises(ValueError, evidence_vector, rows, 5, src, obs)

    def test_ties_and_identity(self):
        base = np.array([2, 2, 4, 4] + list(range(5, 10)))
        zeros = np.zeros(len(base), dtype=np.int8)
        for v in scores(base, zeros, zeros).values():
            np.testing.assert_array_equal(worst(v), base)
        marks = zeros.copy()
        marks[-1] = 1
        self.assertRaises(ValueError, scores, base, marks, zeros)
        orders = scores(base, marks, np.roll(marks, 1))
        self.assertEqual(worst(orders["contract"])[-1], 3)
        self.assertEqual(worst(orders["priority"])[-1], 1)
        self.assertEqual(worst(orders["rotated"])[-1], 9)
