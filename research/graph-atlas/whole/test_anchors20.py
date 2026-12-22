import unittest
from collections import Counter

from whole.anchors20 import (
    evidence,
    literal_hits,
    locations,
    stack,
    stack_hits,
    summarize,
)


class FullRoots(unittest.TestCase):
    def test_stack(self):
        frames = stack("at org.example.Doc.&amp;lt;init&amp;gt;(Doc.java:3)\n"
                       "at org.example.Doc.lambda$read$0(Doc.java:8)\n"
                       "at org.example.Doc.read(Doc.java:8)\n"
                       "at org.example.Doc.read(Doc.java:0)")
        ctor = "main/org/example/Doc.java:1-4 Doc"
        read = "main/org/example/Doc.java:7-8 read"
        other = "main/org/alternate/Doc.java:7-8 read"
        methods = Counter([ctor, read, other])
        wanted = {(stem, method) for _, stem, method, _ in frames}
        hits = list(stack_hits(locations(methods, wanted), frames))
        self.assertEqual(hits, [{ctor}, {read}])
        roles = {ctor: 2, read: 1, other: 0}
        summary = summarize(methods, roles, {ctor, read}, hits, "stack")
        self.assertEqual((summary["known"], summary["extra"], summary["new_any_root"]), (1, 1, 0))

    def test_ambiguity(self):
        methods = Counter(["test", "owner", "alias", "alias"])
        groups = [set(), {""}, {"alias"}, {"test", "owner"}, {"test"}, {"owner"}, {"owner"}]
        rec = summarize(methods, {"test": 0, "owner": 0}, {"owner"}, groups, "logs")
        self.assertEqual((rec["events"], rec["matched"], rec["ambiguous"]), (7, 6, 3))
        self.assertEqual((rec["single"], rec["new_any_root"], rec["new_production_root"]), (2, 2, 1))

    def test_lines(self):
        report = "ERROR [one] slow request timeout\n12:01:00 ERROR [two] slow request timeout"
        rec = evidence({"k": report}, {"k": {"positions": 0, "lines": 1}}, {"k": {"bracket_lines": 1}})
        logs, headers, bracket, _ = rec["k"]
        self.assertEqual(len(logs), 1)
        self.assertEqual(bracket, [report.splitlines()[0]])
        sites = [("a", "m", "A", "error", 7, "slow request timeout")]
        hits = literal_hits(sites, logs, headers)
        self.assertEqual(hits, {"logs": [{"m"}], "headers": []})


if __name__ == "__main__":
    unittest.main()
