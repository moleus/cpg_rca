"""Original controls only. Never mix these examples with historical results."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("WORK", tempfile.gettempdir())
import cohort
import predict
import score


def fixture():
    padding = "\n".join(f"  void quiet{i}() {{}}" for i in range(52))
    return f"""interface Destination {{ void handle(); }}
class Sample {{
  void report(Destination d) {{ String s = "diagnosticStamp"; d.handle(); }}
{padding}
}}
class Left implements Destination {{
  public void handle() {{}}
}}
class Right implements Destination {{
  public void handle() {{}}
}}
""".encode()


def controls():
    return predict.parse("Sample.java", fixture())


def artificial_graph(methods):
    return dict(overlays=["callgraph"],
                methods=[[f"id{i}", m.path, m.start, m.name] for i, m in enumerate(methods)],
                calls=[["id0", "id53", ["id54"]]])


class Ranking(unittest.TestCase):
    def setUp(self):
        self.methods = controls()
        self.graph = artificial_graph(self.methods)
        d, f, n = predict.joern_edges(self.methods, self.graph)
        self.assertEqual(n, 55)
        self.pred = predict.rank("diagnosticStamp", self.methods,
                                 dict(joern=d, fullname=f, ast=predict.ast_edges(self.methods)))

    def test_direct_is_not_filled_by_fullname(self):
        pools = self.pred["pools"]
        self.assertEqual(pools["text"], list(range(50)))
        self.assertEqual(pools["joern"], list(range(49)) + [54])
        self.assertEqual(pools["fullname"], list(range(49)) + [53])
        self.graph["calls"][0][2] = []
        d, f, _ = predict.joern_edges(self.methods, self.graph)
        self.assertFalse(d[0])
        self.assertEqual(f[0], {53})

    def test_exact_anchors(self):
        classes, symbol = predict.exact("example.Right.handle() Left.java", self.methods)
        self.assertEqual(classes[-2:], [1, 1])
        self.assertEqual(symbol[-2:], [2, 3])

    def test_ast_tie_falls_back_and_unique_call_resolves(self):
        self.assertEqual(self.pred["pools"]["ast"], self.pred["pools"]["text"])
        src = b"class A { void go() { ping(1); } void ping(){} void ping(int k){} }"
        self.assertEqual(predict.ast_edges(predict.parse("A.java", src))[0], {2})

    def test_shared_support_then_earliest_seed(self):
        methods = self.methods
        for m in methods[:3]:
            m.terms["needle"] = 1
        g = {0: {52}, 1: {50, 53}, 2: {51, 53}}
        pred = predict.rank("needle", methods, dict.fromkeys(predict.GRAPH, g))
        self.assertEqual(pred["offers"]["joern"][0], 53)
        self.assertEqual(len(set(pred["pools"]["joern"])), 50)

    def test_gains_displacements_and_ties(self):
        rows = [dict(project="toy", labels=t, prediction=self.pred)
                for t in ({54}, {49}, {49, 1}, {54, 1}, {53})]
        stats = score.compare(rows, "joern")
        self.assertEqual((stats["gains"], stats["losses"]), (1, 1))
        self.assertEqual((stats["added_targets"], stats["lost_targets"]), (2, 2))
        self.assertEqual(stats["misses_with_reachable_target"], 1)
        self.assertEqual(stats["new_unlabelled"], 3)

    def test_no_seed_no_graph_promotion(self):
        g = {0: {53}}
        pred = predict.rank("unseenToken", self.methods, dict.fromkeys(predict.GRAPH, g))
        self.assertFalse(pred["seeds"])
        self.assertEqual(pred["pools"]["joern"], pred["pools"]["text"])


class Validation(unittest.TestCase):
    def test_hunk_boundaries(self):
        spans = [["A", 3, 5, "a"], ["A", 6, 8, "b"]]
        self.assertEqual(score.target_for_hunk(spans, "A", 4, 0), 0)
        self.assertIsNone(score.target_for_hunk(spans, "A", 5, 0))
        self.assertIsNone(score.target_for_hunk(spans, "A", 4, 3))
        self.assertIsNone(score.target_for_hunk(spans, "B", 4, 1))
        self.assertIsNone(score.target_for_hunk(spans + [["A", 1, 9, "c"]], "A", 4, 1))
        self.assertEqual(score.HUNK.findall(b"@@ -7 +8 @@ x\n@@ -12,0 +13,2 @@"),
                         [(b"7", b""), (b"12", b"0")])

    def test_old_blob_guard(self):
        file = "src/main/java/Sample.java"
        meta = dict(files={file: cohort.sha(fixture())}, bad=[], spans=[[file, 2, 55, "report"]])
        raw = b":100644 100644 a b M\0" + file.encode() + b"\0"
        closure = dict(commit="fix", parent="old", fix=True, t=1)
        with patch.object(score, "git", side_effect=[raw, b"wrong"]):
            self.assertEqual(score.label("toy", "old", closure, meta)[0], "old_blob_mismatch")
        with patch.object(score, "git", side_effect=[raw, fixture(), b"@@ -3 +3 @@"]):
            state, item = score.label("toy", "old", closure, meta)
            self.assertEqual((state, item["labels"]), ("eligible", {0}))

    def test_filters_and_order(self):
        self.assertTrue(cohort.PROPOSAL.search("Here is a proposed fix for it"))
        self.assertTrue(cohort.PROPOSAL.search("--- a/A.java"))
        self.assertFalse(cohort.production("toy", "src/test/java/Test.java"))
        link = dict(excluded=False, lower=90000, parent="old")
        event = dict(number=4, t=40000, u=40000, title="Unexpected result", body="details")
        with patch.object(cohort, "history", return_value=({4: [link]}, ["old"], [1000])), \
             patch.object(cohort, "git", return_value=b"old\n"):
            self.assertEqual(len(cohort.choose("toy", [event])[0]), 1)
            self.assertFalse(cohort.choose("toy", [dict(event, t=85000, u=85000)])[0])
            self.assertFalse(cohort.choose("toy", [event, event])[0])

    def test_no_degenerate_paired_bounds(self):
        l, u = score.paired_interval(0, 0, 8)
        self.assertAlmostEqual(l, -u)
        self.assertGreater(u, 30)
        self.assertEqual(score.cluster_ci([(0, 5), (0, 2)]), [0, 0])

    def test_fork_must_use_identical_candidates(self):
        methods = controls()
        spans = [[m.path, m.start, m.end, m.name] for m in methods]
        index = {"rev": {"spans": spans}}
        graph = {0: {54}}
        pred = predict.rank("diagnosticStamp", methods, dict.fromkeys(predict.GRAPH, graph))
        source = {"case": dict(snapshot="rev", prediction=pred)}
        fork = dict(snapshot="rev", pool=pred["pools"]["ast"], offers=[54], seeds=pred["seeds"],
                    text=pred["pools"]["text"], index_sha256=cohort.sha(cohort.encode(spans)))
        for key, changed in (("text", []), ("index_sha256", "wrong"), ("seeds", []), ("offers", [53])):
            with self.assertRaises(AssertionError):
                score.join_fork(index, source, {"case": {**fork, key: changed}})
        score.join_fork(index, source, {"case": fork})
        self.assertEqual(pred["pools"]["fork"][-1], 54)

    def test_seal_rejects_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            blind, graphs, out = root / "blind", root / "graphs", root / "out"
            (blind / "rev").mkdir(parents=True)
            graphs.mkdir()
            (blind / "rev" / "Sample.java").write_bytes(fixture())
            cohort.save(blind / "inputs.json", {"case": dict(project="toy", snapshot="rev",
                                                              query="diagnosticStamp")})
            cohort.save(graphs / "rev.json", artificial_graph(controls()))
            predict.predict(blind, graphs, out)
            seal = cohort.sha((out / "manifest.json").read_bytes())
            with patch.object(score, "ROOT", root):
                score.verify(out, seal)
                (out / "case.pred").write_bytes(b"{}")
                with self.assertRaises(ValueError):
                    score.verify(out, seal)


if __name__ == "__main__":
    unittest.main()
