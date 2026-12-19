import base64
import io
import os
import unittest
from unittest.mock import patch

from source import prod
from worker import Worker


class Control(unittest.TestCase):
    @patch.dict(os.environ, {"WHOLE_PLACEBO": "1"})
    def test_strata(self):
        w = Worker(heap=768, cpus=1)
        self.addCleanup(w.close)
        files = {
            "A.java": b"class A { static void error(int x){} int src(){return 5;} void event(){error(src());}}",
            "B.java": b"class B { void warn(int x){} void event(){A.error(4);warn(0);}}",
            "src/test/Tests.java": b"class Tests {void noise(){A.error(4);}}",
        }

        def sample():
            s = io.BytesIO()
            m = w.run(files, {"anchors": ["A.java:1-1 event"]}, prod, s.write)
            self.assertEqual(m["forcedLocal"], 1)
            self.assertEqual(m["forcedGlobal"], 0)
            seq = [line.split("\t") for line in s.getvalue().decode().splitlines()]
            q = [r for r in seq if r[0] == "Q"]
            self.assertEqual(len(q), 399)
            self.assertTrue(all(int(r[2]) == 1 for r in q))
            self.assertTrue(all(int(r[3]) == 1 for r in q[200:]))
            self.assertTrue(65 < sum(int(r[3]) for r in q[1:200]) < 135)
            i = next(r[1] for r in seq if r[0] == "R" and r[2].endswith(" src"))
            d = base64.b64decode(next(r[2] for r in seq if r[0] == "Y" and r[1] == i))
            self.assertEqual(len(d), 399)
            self.assertTrue(
                all((a > 0) == (int(r[3]) == 1) for a, r in zip(d, q, strict=True))
            )
            return d

        self.assertEqual(sample(), sample())
