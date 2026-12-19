import unittest

from past_literal import literal


class LiteralPoint(unittest.TestCase):
    def test_literal_package_is_not_the_operation(self):
        for kind in ("read", "call"):
            self.assertEqual(
                literal(f"123@org/literal/Name.java:46/{kind}/foo"), (True, False)
            )

    def test_literal_and_constant_like_read(self):
        for point in ("read/TRUE_1", "literal/", "literal/4"):
            self.assertEqual(literal("3@a/A.java:15/" + point), (True, True))

    def test_plain_read(self):
        self.assertEqual(literal("4@a/A.java:7/read/value"), (False, False))


if __name__ == "__main__":
    unittest.main()
