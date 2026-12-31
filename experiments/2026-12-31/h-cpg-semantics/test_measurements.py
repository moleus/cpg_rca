"""Offline regression and evidence-removal controls on the saved CPG projection."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from candidates import K, analyze
from score import score

RESULTS = Path("results")


class Measurements(unittest.TestCase):
    def setUp(self):
        self.graph = json.loads((RESULTS / "graph.json").read_text())
        self.pools = json.loads((RESULTS / "pools.json").read_text())
        self.ids = {s.split("// @")[1].strip(): str(n)
                    for n, s in enumerate(Path("fixture/Calls.java").read_text().splitlines(), 1)
                    if "// @" in s}

    def test_static_replay_and_order(self):
        self.assertEqual(K, 2)
        for group in ("methods", "types", "sites"):
            self.graph[group].reverse()
        for s in self.graph["sites"]:
            s["edges"].reverse()
        self.assertEqual(analyze(self.graph), self.pools)

    def test_scores_and_pairs(self):
        with tempfile.TemporaryDirectory(dir=".") as name:
            out = Path(name)
            for f in ("graph.json", "pools.json", "javac.tsv", "observed.tsv"):
                shutil.copy(RESULTS / f, out)
            metrics = score(out)
            for f in ("metrics.json", "paired.tsv"):
                self.assertEqual((out / f).read_bytes(), (RESULTS / f).read_bytes())
            self.assertEqual(metrics["CALL_vs_javac"]["edges"]["exact"], 15)
            self.assertEqual(metrics["METHOD_REF_vs_javac"]["edges"]["exact"], 3)
            self.assertEqual(metrics["all"]["local"]["matched"], 25)
            self.assertEqual(metrics["all"]["local"]["expected"], 28)

    def test_erased_slot_ablation(self):
        i = self.ids["erased"]
        self.assertEqual(self.pools[i]["binding"], ["probe.Text.map:java.lang.String(java.lang.String)"])
        owner = next(t for t in self.graph["types"] if t["owner"] == "probe.Text")
        owner["bindings"] = [b for b in owner["bindings"] if b[1] != "java.lang.Object(java.lang.Object)"]
        updated = analyze(self.graph)
        self.assertEqual(updated[i]["binding"], [])
        self.assertEqual(updated[i]["call"], self.pools[i]["call"])

    def test_local_reference_ablation(self):
        for s in self.graph["sites"]:
            if s["kind"] == "CALL":
                s["localRef"] = []
        updated = analyze(self.graph)
        changed = {i for i in updated if self.pools[i] != updated[i]}
        self.assertEqual(changed, {v for k, v in self.ids.items() if k.startswith("sam_")})
        self.assertTrue(all(not updated[i]["local"] for i in changed))

    def test_inheritance_and_no_spurious_super_expansion(self):
        row = self.pools[self.ids["inherited"]]
        self.assertEqual(row["fullname"], [])
        self.assertEqual(row["call"], ["probe.Base.inherited:java.lang.String()"])
        self.assertEqual(self.pools[self.ids["super"]]["local"], ["probe.Base.serve:java.lang.String()"])

    def test_budget_and_covariance_failures_visible(self):
        for name in ("interface", "sam_bound"):
            row = self.pools[self.ids[name]]["local"]
            self.assertEqual(len(row), 3)
            self.assertTrue(row[K].startswith("probe.Gamma."))
        self.assertEqual(self.pools[self.ids["covariant"]]["local"],
                         ["probe.Base.view:java.lang.CharSequence()"])

    def test_compile_time_overload_selection(self):
        for key, param in (("string", "java.lang.String"), ("object", "java.lang.Object"),
                           ("widen", "long"), ("boxed", "java.lang.Integer")):
            self.assertEqual(self.pools[self.ids[key]]["call"],
                             [f"probe.Pick.choose:java.lang.String({param})"])


if __name__ == "__main__":
    unittest.main()
