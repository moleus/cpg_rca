import unittest

from .witness import documents, proposals, ranks, signals, words


class WitnessControls(unittest.TestCase):
    def setUp(self):
        src = "src/test/java/x/Case.java"
        impl = "src/main/java/x/Thing.java"
        cases = [
            b"@Test void rejectsAmberWalrus(){ thing.reject(); }",
            b"@ParameterizedTest void other(){thing.accept();}",
            b"void testOne(){}",
            b"void testTwo(){}",
            b"void support(){}",
        ]
        self.docs = documents(
            {src: b"\r\n".join(cases), impl: b"void reject(){}\nvoid accept(){}"},
            {
                1: src + ":1-1 rejectsAmberWalrus",
                2: src + ":2-2 other",
                3: src + ":3-3 testOne",
                4: src + ":4-4 testTwo",
                5: src + ":5-5 support",
                6: impl + ":1-1 reject",
                7: impl + ":2-2 accept",
            },
            lambda p: p == impl,
        )
        self.calls = {1: {6, 5}, 2: {7}}

    def test_rotate(self):
        self.assertEqual(set(self.docs[1]), {1, 2, 3, 4})
        result = signals(words("ERROR amber walrus"), self.docs, self.calls)
        self.assertEqual(set(result["test"]), {6})
        self.assertEqual(set(result["rotated"]), {7})
        self.assertFalse(result["lexical"])

    def test_abstain(self):
        self.assertFalse(signals(words("amber"), self.docs, self.calls)["test"])
        self.assertFalse(signals(words("amber walrus"), self.docs, {})["test"])
        self.assertFalse(proposals({i: (1.0, 3) for i in range(4)}))
        self.assertEqual(set(proposals({1: (1.0, 1), 2: (0.5, 1)})), {1})

    def test_ties(self):
        self.assertEqual(ranks({1: 1.0, 2: 1.0}, {2}), 2)
        self.assertEqual(ranks({1: 1.0}, set()), 0)
        self.assertEqual(ranks({1: 1.0, 2: 0.1, 3: 0.9}, {2, 3}), 2)
