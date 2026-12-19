import gzip, json, unittest, zipfile
from pathlib import Path
import numpy as np
from .rerank import cols, scores, rr
from .report import by_key, read, hit


class Sum:
    def decision_function(self, x):
        return x.sum(axis=1)


class Gaps(unittest.TestCase):
    def test_channels(self):
        for c in cols.values():
            self.assertFalse(set(range(85, 90)) & set(c))
        x = np.zeros((20, 112))
        x[0, 90:92] = 1
        x[1, 91] = 1
        x[2, [90, 92]] = 1
        x[3, 93] = 1
        models = {m: Sum() for m in cols}
        a = scores(models, x)
        x[:, 85:90] = np.arange(20)[:, None]
        b = scores(models, x)
        for k in a:
            np.testing.assert_array_equal(a[k], b[k])
        self.assertEqual(list(np.where(a["state"] > a["fusion"])[0]), [0, 2])
        self.assertEqual(list(np.where(a["specific"] > a["state"])[0]), [3])
        np.testing.assert_allclose(rr(np.array([2, 1, 2])), [1 / 12, 1 / 13, 1 / 12])

    def test_anchors(self):
        with zipfile.ZipFile("gaps-training.zip") as z:
            self.assertEqual(len(z.namelist()), 249)
            for repo, issue, name, kind, field in [
                ("karaf", "KARAF-3906", " clear", "guard", "full"),
                ("tez", "TEZ-1912", " close", "override", "writeValueMarker"),
            ]:
                data = json.loads(
                    gzip.decompress(z.read("gaps/" + repo + "/" + issue + ".gz"))
                )
                self.assertTrue(
                    any(
                        k.endswith(name) and t == kind and v[1] == field
                        for k, t, v in data["proof"]
                    )
                )
        early = by_key("rerank-early")
        late = by_key("rerank-late")
        self.assertEqual(early["TEZ-1912"]["state"], "1")
        self.assertEqual(late["KARAF-3906"]["state"], "1")
        self.assertEqual(
            {
                k
                for k, r in (early | late).items()
                if hit(r, "fusion") != hit(r, "state")
            },
            {"TEZ-1912", "KARAF-3906"},
        )

    def test_manifest(self):
        r = read("fourth-lineage")[-1]
        self.assertEqual(r["dataset"], "fourth")
        for c in [
            "shared_projects",
            "shared_ids",
            "shared_revisions",
            "shared_digests",
        ]:
            self.assertEqual(r[c], "0")
        sample = by_key("fourth-pairs")
        prior = by_key("fourth-overlap")
        dropped = {
            k for k in sample if any(prior[k][c] for c in ["raw", "words", "source"])
        }
        self.assertEqual(dropped, {"TAJO-1190", "TAJO-1249", "WICKET-700"})
        self.assertEqual(len(sample), 225)
        if Path("results/rerank-test.csv").exists():
            test = by_key("rerank-test")
            self.assertEqual(test.keys(), sample.keys())
            self.assertEqual(
                {k for k, r in test.items() if not int(r["clean"])}, dropped
            )
            for w in ("dataapps", "frameworks"):
                for r in read("stages-" + w):
                    self.assertEqual(test[r["issue"]]["strict"], r["strict"])

    def test_outcomes(self):
        if not Path("results/gaps-audit.csv").exists():
            self.skipTest("awaiting fourth evaluation")
        detail = by_key("gaps-audit")
        predictions = by_key("rerank-test")
        self.assertEqual(
            set(detail), {k for k, r in predictions.items() if int(r["strict"])}
        )
        totals = read("gaps-population")
        for r in totals:
            self.assertEqual(
                int(r["n"]),
                sum(
                    int(r[m])
                    for m in "logger adjacent same_file unresolved unmapped remote".split()
                ),
            )
            self.assertEqual(r["both"], r["javac"])
            self.assertEqual(r["both"], r["indexed"])
        for key, row in detail.items():
            self.assertEqual(int(row["state"]), int(hit(predictions[key], "state")))
            self.assertLessEqual(int(row["state"]), int(row["retrieved"]))
            self.assertLessEqual(int(row["prior"]), int(row["slice_pool"]))
            self.assertLessEqual(int(row["slice_pool"]), int(row["retrieved"]))
        for row in read("gaps-contrasts"):
            self.assertEqual(
                sum(int(row[m]) for m in ("wins", "losses", "both", "neither")),
                sum(
                    row["population"] == "raw" or int(r["clean"])
                    for r in detail.values()
                ),
            )
