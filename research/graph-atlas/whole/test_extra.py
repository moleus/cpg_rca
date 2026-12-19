import io
import unittest

from extra_score import check_path
from source import prod
from worker import Worker


class More(unittest.TestCase):
    def setUp(self):
        self.w = Worker(heap=768, cpus=1, detail=True, extra=True)
        self.addCleanup(self.w.close)

    def graph(self, files, roots):
        buf = io.BytesIO()
        s = self.w.run(
            {k: v.encode() for k, v in files.items()},
            roots,
            prod,
            buf.write,
            dump=False,
        )
        self.assertEqual(s["syntax"] + s["diagnostics"] + s["capped"], 0)
        rows = [l.split("\t") for l in buf.getvalue().decode().splitlines()]
        header = next(r[2:] for r in rows if r[:2] == ["Z", "0"])
        records = {r[1]: r for r in rows if r[0] == "R"}
        extra = {
            records[r[1]][2]: dict(zip(header, map(int, r[2:]), strict=True))
            for r in rows
            if r[0] == "Z" and r[1] != "0"
        }
        for r in rows:
            if r[0] == "B":
                check_path(r[3], int(r[2]), s["nodes"])
        return s, {r[2]: int(r[12]) for r in records.values()}, extra

    def test_long_chain(self):
        body = ["class T {", "int root(){return 8;}", "int f0(){return root();}"]
        body.extend(f"int f{i}(){{return f{i - 1}();}}" for i in range(1, 35))
        body.extend(["void error(int n){}", "void trigger(){error(f34());}", "}"])
        s, short, extra = self.graph(
            {"T.java": "\n".join(body)},
            {"anchors": ["T.java:1-45 trigger"], "lines": ["T\ttrigger\t39"]},
        )
        key = "T.java:2-2 root"
        self.assertEqual(short[key], -1)
        self.assertGreater(extra[key]["deep_receiver"], 24)
        self.assertGreater(extra[key]["deep_bothcall"], 24)
        self.assertEqual(s["extra_matchedLines"], 1)

    def test_filter_and_unique_frame(self):
        files = {
            "p/P.java": "package p; class P {static int source(){return 5;} void error(int x){}\nvoid entry(){error(Tests.get());} }",
            "src/test/Tests.java": "package p; class Tests {static int get(){return P.source();}}",
            "q/P.java": "package q; class P {void a(){}\nvoid entry(){a();} }",
        }
        s, short, extra = self.graph(
            files,
            {
                "anchors": ["p/P.java:2-2 entry"],
                "lines": ["P\tentry\t2", "T\tmissing\t100", "Tests\tget\t1"],
            },
        )
        self.assertEqual(
            (s["extra_ambiguous"], s["extra_absent"], s["extra_unique"]), (1, 1, 1)
        )
        key = "p/P.java:1-1 source"
        self.assertGreater(short[key], 0)
        self.assertEqual(extra[key]["prod_walk"], -1)
        self.assertEqual(extra[key]["stack_only"], -1)

    def test_crossed_return(self):
        check_path("4:argument:8,5:return:8,7", 2, 11)
        with self.assertRaises(AssertionError):
            check_path("4:argument:9,5:return:8,7", 2, 11)
