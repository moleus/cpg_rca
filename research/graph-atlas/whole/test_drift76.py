import unittest

import numpy as np

from whole.drift76 import OPS, check_probes, operator, reorder, signals, triggers


def row(i, stem, role="0", prod="1"):
    r = [""] * 25
    r[1], r[2], r[3], r[15] = str(i), f"{stem}.java:2-2 read", prod, role
    return r


class DriftTests(unittest.TestCase):
    def test_operator(self):
        flags, names = triggers((
            ["DOMException: namespace", "EmptyStackException", "Invalid URI https://example.invalid/{a}"],
            ["ClassNotFoundException: -x", "Boolean cannot be cast to [B"], []))
        self.assertEqual(flags, set(OPS))
        self.assertFalse(names)
        for i, body in enumerate((
            "if(ctx.getStackSize()>0) ctx.restore();",
            r'x.replace("\n", " ").replace("\r", " ")',
            "d.createElementNS(null,n);",
            "return (byte[]) o;",
            "if (b < 33 || b == 91 || b == 125) out.append('%');",
            "if (b < 33 || b == 91 || b == 0x7B) {out.append('%');",
        )):
            self.assertEqual(operator(flags, body), 1 << i)
            self.assertEqual(operator(set(), body), 0)
            self.assertEqual(operator(flags, "// " + body), 0)
        self.assertEqual(operator(flags, "if(stack.size()>1) stack.pop();"), 0)
        self.assertEqual(operator(flags, "if(b<0x21 || b==123 || b==125) out.append('%');"), 0)
        self.assertFalse(triggers(([], [], ["a.Outer$2.read(Outer.java:7)"]))[1])

    def test_inner(self):
        _, keys = triggers(([], [], ["foo.Bar$Reader.read(Bar.java:10)"]))
        self.assertEqual(keys, {("Bar", "Reader", "read")})
        data = b"class A { static class Reader {\rvoid read() {}\r} }"
        other = data.replace(b"Reader", b"Writer")
        src = {"A.java": data, "B.java": other}
        rows = [row(1, "A"), row(2, "B")]
        m, _, valid, bad = signals(rows, 2, src, set(), keys)
        self.assertEqual((valid, bad), (2, 0))
        self.assertEqual(m["method"].tolist(), [1, 1])
        self.assertEqual(m["owner"].tolist(), [1, 0])
        self.assertEqual(m["rotate"].tolist(), [0, 1])
        src["B.java"] = data
        self.assertFalse(signals(rows, 2, src, set(), keys)[0]["owner"].any())
        for excluded in (row(1, "A", "1"), row(1, "A", prod="0"), row(1, "Bar")):
            self.assertFalse(signals([excluded], 1, {**src, "Bar.java": data}, set(), keys)[0]["joint"].any())

    def test_controls(self):
        rows = [{"operator": x, "failed": "1", "control": "0"} for x in OPS]
        check_probes(rows)
        rows[0]["control"] = "1"
        with self.assertRaises(ValueError):
            check_probes(rows)
        with self.assertRaises(ValueError):
            signals([row(2, "A")], 1, {}, set(), set())

    def test_cut(self):
        base = np.array([1, 2, 3, 4, 5, 6, 7, 8, 10, 10, 11, 12])
        marks = np.zeros(12, dtype=np.uint8)
        marks[-1] = 1
        self.assertEqual(reorder(base, marks).tolist(), [1, 2, 3, 4, 5, 6, 8, 9, 11, 11, 12, 7])
        self.assertEqual(reorder(base, 0*marks).tolist(), base.tolist())
