import gzip, json, unittest, zipfile
from pathlib import Path
import numpy as np
from .value_rank import combine, inputs
from .report import by_key, read, hit


class Values(unittest.TestCase):
    def test_isolation(self):
        self.assertFalse(set(range(85, 90)) & set(inputs))
        v = np.zeros((18, 15))
        v[11, 7] = 1
        v[13, 7:9] = 1
        base = np.linspace(0.35, 0.02, 12)

        def run():
            return combine(base, np.zeros(18), v)["selective"]

        self.assertEqual(int(np.argmax(run())), 11)
        v[15, 7] = 0.5
        self.assertEqual(int(np.argmax(run())), 0)
        v[17, 0] = 1
        self.assertEqual(int(np.argmax(run())), 17)

    def test_archive(self):
        with zipfile.ZipFile("valueflow-training.zip") as z:
            self.assertEqual(len(set(z.namelist())), 287)
            for k, idx in [("WICKET-1701", 1), ("WICKET-3387", 7)]:
                d = json.loads(gzip.decompress(z.read("valueflow/wicket/" + k + ".gz")))
                self.assertEqual(k, d["issue"])
                self.assertTrue(any(v[idx] > 0 for v in d["values"].values()))
        for part in ["early", "late", "fourth"]:
            controls = by_key("rerank-" + ("test" if part == "fourth" else part))
            for r in read("values-" + part):
                self.assertEqual(controls[r["issue"]]["state"], r["state"])
                self.assertLessEqual(int(r["previous"]), int(r["retrieved"]))

    def test_interventions(self):
        rows = read("serialization")
        self.assertEqual(len(rows), 36)
        for r in rows:
            expected = {
                "parent": r["observed"],
                "fix": "round_trip",
                "transient_only": "null_cache",
                "restore_cache": "java.lang.ref.SoftReference",
            }
            self.assertEqual(r["outcome"], expected[r["revision"]])
        self.assertEqual(len(read("factory-types")), 42)
        paths = read("factory-development")
        self.assertTrue(
            any(
                r["issue"] == "WICKET-819"
                and r["name"] == "getAttributes"
                and r["assigned"] == "fontAttributes"
                and r["method"].endswith(" setFont")
                for r in paths
            )
        )

    def test_fifth(self):
        if not Path("results/values-test.csv").exists():
            self.skipTest("awaiting independent test")
        outcomes = by_key("values-test")
        self.assertEqual(outcomes.keys(), by_key("fifth-pairs").keys())
        self.assertEqual(sum(int(r["clean"]) for r in outcomes.values()), 169)
        for k, r in outcomes.items():
            self.assertEqual(
                int(r["clean"]), int(k != "SYNCOPE-103" and r["repo"] != "jackrabbit")
            )
            self.assertLessEqual(int(r["previous"]), int(r["retrieved"]))
            self.assertLessEqual(int(r["retrieved"]), int(r["gold"]))
            self.assertLessEqual(hit(r, "selective"), int(r["retrieved"]) > 0)
