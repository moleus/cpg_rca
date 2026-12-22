import unittest
from hashlib import sha256

import numpy as np

from whole.binding50 import bind
from whole.operations46 import signals
from whole.test_operations46 import method


class InterfaceTest(unittest.TestCase):
    def test_exact_name(self):
        rows = [method(1, "deleteRemoteFile", role=1),
                method(2, "deleteRemoteFile", "B"),
                method(3, "removeRemoteFile", "C"),
                method(4, "removeRemoteFileFromDisk", "D"),
                method(5, "getRemoteFile", "E"),
                method(6, "removeRemoteFile", "F", production=0)]
        names = {sha256(s.encode()).hexdigest() for s in ("removeRemoteFile", "getRemoteFile")}
        marks = signals(rows)[1]
        base = np.array([1, 2, 5, 3, 5, 6])
        flags, orders = bind(rows, base, marks, names)
        self.assertEqual(flags["interface"].tolist(), [0, 0, 1, 0, 0, 0])
        self.assertEqual(flags["shift"].tolist(), [0, 0, 0, 0, 1, 0])
        self.assertEqual(np.argmax(orders["interface"]), 2)
        _, none = bind(rows, base, marks, set())
        np.testing.assert_array_equal(none["interface"], -base)
        with self.assertRaises(ValueError):
            bind(rows, base, np.ones(6), names)
        rows[0][0] = "unexpected"
        with self.assertRaises(ValueError):
            bind(rows, base, marks, names)
