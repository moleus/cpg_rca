import hashlib
import io
import os
import unittest
from pathlib import Path

from factor import decode, marginals, odds
from worker import Worker


class StructuralControl(unittest.TestCase):
    def test_exact_ties(self):
        self.assertAlmostEqual(odds(3, 1, 2), 2 / 3)
        self.assertAlmostEqual(odds(12, 1, 10), 10 / 12)
        self.assertEqual(odds(1, 0), 0)
        self.assertEqual(odds(2, 1), 1)
        self.assertEqual(odds(5, 2, 0), 0)

    def test_independent_and_interactive(self):
        common = [int(i & 3 == 3) for i in range(16)]
        self.assertAlmostEqual(marginals(common, 1), 0.5)
        self.assertAlmostEqual(marginals(common, 2), 0.5)
        self.assertEqual(marginals(common, 4), 0)
        self.assertAlmostEqual(marginals(list(range(16)), 8), 8)

    @unittest.skipUnless(
        (Path(os.getenv("WHOLE_CLASSES", ".")) / "Factor.class").exists(),
        "requires factor-build.sh",
    )
    def test_mechanisms(self):
        w = Worker(heap=768, cpus=1)
        try:
            files = {
                "A.java": b"""class A {
             static int x,y;
             static int value(){return 4;}
             static int guard(){return 5;}
             void print(){if(guard()>0) error(x + value());}
             static void target(){x=3;}
             static void other(){y=8;}
             void error(int v){}
             }"""
            }

            def check():
                stream = io.BytesIO()
                stats = w.run(
                    files,
                    {"anchors": ["A.java:5-5 print"]},
                    lambda _: True,
                    stream.write,
                )
                records = stream.getvalue().splitlines(keepends=True)
                payload = b"".join(
                    l for l in records if l[:2] in (b"U\t", b"I\t", b"J\t", b"D\t")
                )
                ids = {
                    l.split(b"\t")[2].split()[-1].decode(): int(l.split(b"\t")[1]) - 1
                    for l in records
                    if l.startswith(b"R\t")
                }
                stats["raw_sha256"] = hashlib.sha256(payload).hexdigest()
                d, changed, _, _, _, _ = decode(io.BytesIO(payload), stats)
                self.assertEqual(stats["syntax"] + stats["diagnostics"], 0)
                for name, mask in [("value", 1), ("target", 2), ("guard", 5)]:
                    for m in range(16):
                        self.assertEqual(
                            d[ids[name], m] > 0, (mask & m) == mask, (name, m)
                        )
                self.assertFalse(d[ids["other"], :16].any())
                self.assertTrue(changed[16:].any())
                self.assertTrue(d[ids["other"], 16:].any())
                return payload

            self.assertEqual(check(), check())
        finally:
            w.close()
