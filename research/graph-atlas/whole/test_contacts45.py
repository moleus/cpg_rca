import unittest

from contacts45 import digest, match


class TestContacts(unittest.TestCase):
    def test_exact(self):
        rows = [
            ("i", "1", "p/A.java:10-30 foo"),
            ("i", "2", "p/A.java:15-20 bar"),
            ("i", "3", "q/A.java:10-30 foo"),
            ("i", "u1", "p/A.java:10-31 foo"),
            ("i", "4", "p/A.java:40-41 foo"),
        ]
        point = {"line": "15", "path_sha256": digest("p/A.java"), "method_sha256": digest("foo")}
        (result,) = match([point], rows)
        self.assertEqual(result[1:], ({"1", "2", "4"}, {"u1"}, {"1", "4"}, {"1", "2"}, {"1"}))

    def test_no_guess(self):
        rows = [("i", "1", "p/A.java:10-30 foo"), ("i", "2", "p/A.java:10-30 foo")]
        point = {"line": "30", "path_sha256": digest("p/A.java"), "method_sha256": digest("foo")}
        name = {**point, "line": "0", "method_sha256": ""}
        missing = {**point, "path_sha256": digest("no/A.java")}
        a, b, c = match([point, name, missing], rows)
        self.assertEqual(a[-1], {"1", "2"})
        self.assertEqual(b[1], a[1])
        self.assertEqual(b[-1], set())
        self.assertFalse(any(c[1:]))
