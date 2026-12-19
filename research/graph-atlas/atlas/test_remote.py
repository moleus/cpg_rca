import csv, json, gzip, unittest, zipfile
from collections import Counter
from pathlib import Path
from .report import by_key, read, hit


class Remote(unittest.TestCase):
    def test_scopes(self):
        ranks = by_key("mechanism-dev")
        self.assertEqual(
            Counter(r["scope"] for r in ranks.values()),
            dict(remote=104, unresolved=137, same_file=22, adjacent=5, logger=3),
        )
        self.assertEqual(ranks.keys(), by_key("changes-dev").keys())
        self.assertEqual(
            ranks.keys(), (by_key("zookeeper-links") | by_key("flink-links")).keys()
        )
        with open("mechanisms.csv") as f:
            names = [r["issue"] for r in csv.DictReader(f)]
        self.assertCountEqual(names, ranks.keys())

    def test_stages(self):
        for path in sorted(Path(".").glob("remote-*.zip")):
            wave = path.stem.split("-", 1)[1]
            ranks = by_key("mechanism-" + wave)
            with zipfile.ZipFile(path) as z:
                self.assertEqual(len(z.namelist()), len(ranks))
                keys = set()
                for member in z.namelist():
                    d = json.loads(gzip.decompress(z.read(member)))
                    keys.add(d["issue"])
                    r = ranks[d["issue"]]
                    gold = set(d["gold"])
                    pool = d["features"]
                    self.assertEqual(len(pool), int(r["candidates"]))
                    self.assertEqual(len(gold & pool.keys()), int(r["retrieved"]))
                    self.assertEqual(
                        int(r["on_stack"]),
                        int(any(pool[k][32] > 0.001 for k in gold & pool.keys())),
                    )
                    self.assertTrue(all(pool[k][32] > 0.001 for k in d["stack"]))
                    if d["scope"] == "remote":
                        self.assertTrue(gold and d["anchors"])
                        self.assertFalse(
                            {k.split(":")[0] for k in gold}
                            & {k.split(":")[0] for k in d["anchors"]}
                        )
                        self.assertFalse(any(pool[k][4] for k in gold & pool.keys()))
                    if hit(r, "distant"):
                        self.assertTrue(gold.intersection(json.loads(r["top"])))
                self.assertEqual(keys, ranks.keys())

    def test_external(self):
        pairs = by_key("external-pairs")
        self.assertEqual(len(pairs), 787)
        self.assertEqual(len({r["fix"] for r in pairs.values()}), 787)
        overlap = by_key("external-overlap")
        self.assertTrue(
            all(not overlap[k]["source"] and not overlap[k]["raw"] for k in pairs)
        )
        self.assertEqual([k for k in pairs if overlap[k]["words"]], ["HDDS-2594"])

    def test_observations(self):
        rows = read("runtime")
        self.assertEqual(len(rows), 10)
        values = {(r["revision"], r["case"]): r["result"] for r in rows}
        self.assertEqual(values["parent", "metric_Integer"], "default")
        self.assertEqual(values["fix", "metric_Integer"], "9999")
        self.assertEqual(
            {r["field"] for r in read("codeql-transfer")},
            {"maxBufferSize", "extraMaxBufferSize"},
        )
