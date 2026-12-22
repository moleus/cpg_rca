import unittest

import numpy as np

from whole.operations46 import name, score, signals


def method(i, key, path="A", role=0, production=1):
    return ["", str(i), f"{path}.java:4-7 {key}", str(production)] + [""] * 11 + [str(role)]


class OperationTest(unittest.TestCase):
    def test_action_and_object(self):
        rows = [method(1, "registerWorkItemDefinition", role=1),
                method(2, "registerWorkItem", "B"), method(3, "createWorkItem", "C"),
                method(4, "removeWorkItem", "D"), method(5, "getItemWork", "E"),
                method(6, "registerWorkItemInfo", "F"), method(7, "registerWorkItem")]
        flags = signals(rows)
        self.assertEqual(flags[0].tolist(), [0, 1, 0, 0, 0, 0, 0])
        self.assertEqual(flags[1].tolist(), [0, 1, 1, 0, 0, 0, 0])
        self.assertEqual(flags[2].tolist(), [0, 1, 1, 1, 0, 0, 0])
        self.assertEqual(flags[3].tolist(), [0, 0, 0, 0, 1, 1, 0])

    def test_no_guess(self):
        for raw in ("AlphaBetaThing", "x", "eatOrange", "getOneOne", "put2Elements"):
            self.assertFalse(name(f"A.java:2-3 {raw}")[1])
        self.assertFalse(signals([]).any())
        rows = [method(1, "getJobList", role=3), method("u1", "fetchJobList", "B"),
                method(2, "readJobList", "C", production=0), method(3, "getJobList", "D", role=2)]
        self.assertFalse(signals(rows).any())

    def test_protect(self):
        rows = [method(i + 1, "doWork") for i in range(12)]
        rows[0] = method(1, "deleteRemoteFile", role=1)
        rows[11] = method(12, "removeRemoteFile", "B")
        _, ranks = score(rows, np.arange(1, 13))
        self.assertEqual(np.argsort(-ranks["bounded"])[:9].tolist(), [*range(8), 11])
        self.assertEqual(np.argmax(ranks["operation"]), 11)
