import unittest

import numpy as np

from .failure_signals import matrices, order, query, recover, scores


class FailureSignals(unittest.TestCase):
    def test_split_delimiter(self):
        line = "ERROR: query failed with delimiter '"
        second = "', separator : String index out of range: -1"
        text = f"{line}\r\n{second}\r\nString index out of range: -37"
        self.assertEqual(recover(text, [line]), [second])
        self.assertEqual(recover(text, []), [])
        signals = query([second], [])
        self.assertEqual(scores(signals, "", "", "x.substring(0,x.length()-1)")[0], 1)
        self.assertEqual(scores(signals, "", "", "x.substring(0,y.length()-1)")[0], 0)
        self.assertFalse(query(["String index out of range: 1"], []))

    def test_nested_exception(self):
        stamp = "2001/01/01 03:04:05 - Worker - "
        outer = stamp + "ERROR: failed"
        inner = 'a.b.ReadException: streamInvalid encoding name "cp1252"'
        text = "\n".join(
            [outer, stamp + inner, stamp.replace("Worker", "Other") + inner]
        )
        self.assertEqual(recover(text, [outer]), [inner])
        signals = query([inner], [])
        self.assertEqual(scores(signals, "", "", 'writer("file.encoding")')[1], 2)
        self.assertEqual(scores(signals, "", "", 'writer("output")')[1], 0)

    def test_cast_and_class(self):
        s = query(["class java.lang.String cannot be cast to class java.lang.Long"], [])
        self.assertEqual(scores(s, "", "", "a instanceof Long")[2], 0)
        body = "if(a instanceof Long || a instanceof String) return a.toString();"
        self.assertEqual(scores(s, "", "", body)[2], 2)
        logs = ["java.lang.ExceptionInInitializerError", "missing a.b.RowReader"]
        self.assertFalse(query(logs, ["a.b.Store.go(Store.java:37)"]))
        for name in ("<clinit>", ""):
            s = query(logs, [f"a.b.Store.{name}(Store.java:37)"])
            self.assertEqual(scores(s, "Store", "newRowReader", "")[3], 1)
            self.assertEqual(scores(s, "Other", "newRowReader", "")[3], 0)

    def test_pool_and_ties(self):
        files = {"m/A.java": b"x.substring(0,x.length()-1)\nnoop();"}
        rows = [
            ["k", str(i), f"m/A.java:{n}-{n} foo", "1"] + [""] * 14 + [str(d)]
            for i, (n, d) in enumerate([(1, -1), (2, 1), (1, 2), (3, 1)])
        ]
        views = {}, {"negative_end": True}
        ev, bad = matrices(rows, files, views)
        self.assertEqual(bad, 1)
        a = np.array([3, 9, 3, 9])
        self.assertEqual(order(a, ev[0], rows, True).tolist(), [-4, -2, -4, -2])
        self.assertEqual(order(a, ev[1], rows, False).tolist(), [0, -2, 0, -2])
        self.assertEqual(order(a, ev[1], rows, True).tolist(), [4, -2, 8, -2])
