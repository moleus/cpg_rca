import io
import unittest

from score import rank
from source import oid, prod, validate
from worker import Worker, files_for, modes


class Proof(unittest.TestCase):
    def test_hash_and_truncation(self):
        blob = oid("blob", b"class A {}")
        tree = oid("tree", b"100644 A.java\0" + bytes.fromhex(blob))
        item = {
            "sha": tree,
            "truncated": False,
            "tree": [{"sha": blob, "path": "A.java", "mode": "100644", "type": "blob"}],
        }
        self.assertEqual(validate(item), {"A.java": blob})
        with self.assertRaises(AssertionError):
            validate(dict(item, truncated=True))
        item["tree"][0]["path"] = "B.java"
        with self.assertRaises(AssertionError):
            validate(item)

    def test_input_scope(self):
        sources = {
            path: b""
            for path in [
                "p/A.java",
                "src/test/B.java",
                "p/generated/C.java",
                "module-info.java",
            ]
        }
        self.assertEqual(files_for(sources, "all", [], prod), sources)
        self.assertEqual(
            set(files_for(sources, "selected", ["p/A.java"], prod)), {"p/A.java"}
        )
        with self.assertRaises(AssertionError):
            files_for(sources, "selected", ["p/Missing.java"], prod)

    def test_worst_tie(self):
        self.assertEqual(rank([5, 4, 4, 1], [False, True, False, False]), 3)
        self.assertEqual(rank([2], [False]), 0)

    def test_log_info_only_in_matched_methods(self):
        source = b"""class Q {
            void logInfo(int n){}
            void logInfoDetail(int n){}
            int read(){return 7;}
            void receive(){logInfo(read()); logInfo(1);}
            void unrelated(){logInfo(read());}
            void nearby(){logInfoDetail(read());}
        }"""
        anchors = ["Q.java:5-5 receive", "Q.java:7-7 nearby"]
        digests = []
        for enabled in (False, True):
            worker = Worker(heap=768, cpus=1, log_info=enabled)
            try:
                out = io.BytesIO()
                stats = worker.run({"Q.java": source}, {"anchors": anchors}, prod, out.write)
                digests.append(stats["digest"])
                self.assertEqual(stats["logMethods"], 2)
                self.assertEqual(stats["logs"], 2 if enabled else 0)
                records = [r.split("\t") for r in out.getvalue().decode().splitlines()]
                read = next(r for r in records if r[0] == "R" and r[2].endswith(" read"))
                self.assertEqual(int(read[10]) > 0, enabled)
                if enabled:
                    self.assertEqual(stats["logInfoCalls"], 2)
                    self.assertEqual(stats["logOwners"], 1)
                    self.assertEqual(stats["logWithoutCall"], 1)
            finally:
                worker.close()
        self.assertEqual(*digests)

    def test_path_and_controls(self):
        w = Worker(heap=768, cpus=1)
        try:
            files = {
                "a/A.java": b"package a; class A {int x,y; static int z; int get(){return x;} void set(int v){x=v;} void noise(){y=9;} static void put(){z=9;} }",
                "b/B.java": b"package a; class B {void error(int x){} void log(A a){int v=a.get();error(v+A.z);} }",
                "c/C.java": b"package a; class C {void write(A a){a.set(37);} }",
            }
            seeds = {"anchors": ["b/B.java:1-1 log"]}

            def run():
                s = io.BytesIO()
                meta = w.run(files, seeds, prod, s.write, True)
                records = [l.split("\t") for l in s.getvalue().decode().splitlines()]
                self.assertEqual(meta["parsed"], 3)
                self.assertEqual(
                    meta["diagnostics"] + meta["syntax"] + meta["unvisitedSites"], 0
                )
                self.assertGreater(meta["edge_argument"], 0)
                self.assertGreater(meta["edge_return"], 0)
                self.assertGreater(meta["decl_static"], 0)
                self.assertGreater(meta["decl_instance"], 0)
                self.assertGreater(meta["decl_local"], 0)
                nodes = {r[1] for r in records if r[0] == "N"}
                self.assertEqual(len(nodes), meta["nodes"])
                self.assertTrue(
                    all(r[1] in nodes and r[2] in nodes for r in records if r[0] == "E")
                )
                dist = {
                    r[2].split()[-1]: int(r[10 + 2 * modes.index("receiver")])
                    for r in records
                    if r[0] == "R"
                }
                for name in ("get", "set", "put", "write"):
                    self.assertGreater(dist[name], 0)
                self.assertEqual(dist["noise"], -1)
                return meta["digest"]

            self.assertEqual(run(), run())
        finally:
            w.close()
