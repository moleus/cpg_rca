import gzip, json, unittest, zipfile
import numpy as np
from .report import by_key, read, hit
from .transfer import columns, predict, rank


class Sum:
    def decision_function(self, x):
        return x.sum(axis=1)


class Transfer(unittest.TestCase):
    def test_isolation(self):
        x = np.ones((17, 90), dtype=np.float32)
        x[:, 63] = np.arange(17) % 2
        y = np.arange(17) == 3

        def score():
            row = next(
                predict([({}, list(range(17)), x, y)], {m: Sum() for m in columns})
            )
            return {
                k: v
                for k, v in row.items()
                if not k.startswith(("hint", "title", "combined"))
            }

        a = score()
        x[:, 85:] = np.arange(17)[:, None] * 5
        x[::2, :63] = 77
        self.assertEqual(a, score())
        self.assertEqual(rank(np.zeros(17), y), 17)
        self.assertEqual(rank(np.zeros(17), np.zeros(17, dtype=bool)), 0)

    def test_development(self):
        rows = read("transfer-explore")
        self.assertEqual(len(rows), 98)
        self.assertEqual(sum(int(r["original"]) > 0 for r in rows), 77)
        self.assertEqual(sum(int(r["retrieved"]) > 0 for r in rows), 90)
        self.assertFalse(any(hit(r, "mixed") and not int(r["original"]) for r in rows))
        with zipfile.ZipFile("handoff-training.zip") as z:
            self.assertEqual(len(z.namelist()), 177)
            for path in z.namelist():
                d = json.loads(gzip.decompress(z.read(path)))
                self.assertTrue(all(len(v) == 27 for v in d["values"].values()))
                self.assertTrue(all(z[1] in d["values"] for z in d["proof"]))

    def test_external(self):
        from pathlib import Path

        for wave in ("batch", "services"):
            if not Path("handoff-" + wave + ".zip").exists():
                continue
            outcomes = by_key("transfer-" + wave)
            stages = by_key("stages-" + wave)
            self.assertEqual(outcomes.keys(), stages.keys())
            with (
                zipfile.ZipFile("remote-" + wave + ".zip") as base,
                zipfile.ZipFile("handoff-" + wave + ".zip") as ext,
            ):
                self.assertEqual(len(ext.namelist()), len(stages))
                for member in base.namelist():
                    d = json.loads(gzip.decompress(base.read(member)))
                    h = json.loads(
                        gzip.decompress(
                            ext.read(member.replace("remote/", "handoff/", 1))
                        )
                    )
                    k = d["issue"]
                    r = outcomes[k]
                    self.assertEqual(r["strict"], stages[k]["strict"])
                    if int(r["strict"]):
                        self.assertGreaterEqual(int(r["retrieved"]), int(r["original"]))
                    for m in ("mixed", "bridge", "rescue"):
                        top = json.loads(r[m + "_top"])
                        self.assertTrue(all(h["values"][t][0] for t in top))
                        if hit(r, m):
                            self.assertTrue(set(d["gold"]).intersection(top))
