import gzip, json, unittest, zipfile
from .report import by_key, read
from .raw_frames import positions, status
from .carrier_rank import fingerprint


class Carriers(unittest.TestCase):
    def test_loose_frames(self):
        text = "pkg.Type.&lt;init&gt;(Type.java:10)\nat a.b.Nested$Child.lambda$run$0(Nested.java)\nmodule@8/x.Writer.save(Unknown Source)"
        pos = list(positions(text))
        self.assertEqual(pos, [("Type", "Type"), ("Nested", "run"), ("Writer", "save")])
        self.assertEqual(status(["path/Type.java:4-7 Type"], pos), (1, 1))
        self.assertEqual(status(["path/Type.java:8-9 other"], pos), (0, 1))
        self.assertEqual(status(["path/Other.java:8-9 run"], pos), (0, 0))
        data = by_key("raw-frames")
        self.assertEqual(
            {
                k
                for k, r in data.items()
                if int(r["historical"]) and int(r["frame_method"])
            },
            {"IOTDB-4117", "KYLIN-4307", "FELIX-1433"},
        )

    def test_carrier_witness(self):
        with zipfile.ZipFile("carriers-training.zip") as z:
            self.assertEqual(len(set(z.namelist())), 316)
            for name in z.namelist():
                item = json.loads(gzip.decompress(z.read(name)))
                self.assertNotIn("stems", item)
                self.assertTrue(all(len(x) == 64 for x in item["stem_hashes"]))
                self.assertFalse(set(item["frames"]) & item["values"].keys())
                self.assertFalse(set(item["frames"]) & set(item["added"]))
                if item["issue"] == "FELIX-6386":
                    witness = [
                        "State",
                        "AbstractState",
                        "ConfigList",
                        "Config.properties",
                    ]
                    keys = [
                        k
                        for k, v in item["proof"].items()
                        if v == witness and k.endswith(" Config")
                    ]
                    self.assertIn(fingerprint("State"), item["stem_hashes"])
                    self.assertEqual(len(keys), 1)
                    self.assertEqual(item["values"][keys[0]][18], 1)
                    self.assertEqual(item["values"][keys[0]][3], 1)

    def test_stream(self):
        before = {
            (r["revision"], r["input"]): r["sha256"]
            for r in read("persist")
            if r["mode"] == "write"
        }
        rows = read("observed-paths")
        self.assertEqual(len(rows), 12)
        for r in rows:
            self.assertEqual(before[r["revision"], r["input"]], r["sha256"])
            self.assertEqual(
                r["actual"],
                r["input"] if r["revision"] == "parent" else "java.util.Hashtable",
            )
            self.assertEqual(
                r["frames"].split("/"),
                [
                    name + ".writeObject"
                    for name in ["Config", "ConfigList", "AbstractState"]
                ],
            )

    def test_retrospective(self):
        review = by_key("raw-frames")
        count = 0
        for phase in ["early", "late", "fourth", "fifth"]:
            for r in read("carriers-" + phase):
                self.assertEqual(r["frame_gold"], review[r["issue"]]["frame_method"])
                if int(r["strict6"]):
                    count += 1
                    self.assertLessEqual(int(r["before"]), int(r["retrieved"]))
        self.assertEqual(count, 234)
        self.assertEqual(by_key("carriers-fifth")["FELIX-6386"]["light"], "1")

    def test_external(self):
        rows = by_key("carriers-audit")
        raw = by_key("carriers-test")
        self.assertEqual(len(raw), 163)
        self.assertEqual({k for k, r in raw.items() if int(r["strict6"])}, rows.keys())
        self.assertEqual(
            {k for k, r in rows.items() if int(r["missing"])},
            {"JENA-1236", "OFBIZ-2139"},
        )
        self.assertEqual(
            {k for k, r in rows.items() if r["light"] != r["substantive"]},
            {"JENA-1136"},
        )
        for k, r in rows.items():
            self.assertEqual(
                sum(int(r[m]) for m in ("missing", "rank_miss", "light")), 1
            )
            self.assertEqual(int(r["light"]), int(0 < int(raw[k]["light"]) <= 10))
            self.assertEqual(int(r["light"]), int(r["soft"]))
            self.assertEqual(raw[k]["frame_gold"], "0")
            self.assertEqual(raw[k]["clean"], "1")
        primary = read("through-six-summary")[0]
        self.assertEqual(
            [
                int(primary[m])
                for m in ("n", "projects", "missing", "rank", "hit", "substantive")
            ],
            [255, 26, 43, 159, 53, 52],
        )

    def test_clock(self):
        data = by_key("drift")
        self.assertEqual(len(data), 526)
        for k, r in data.items():
            self.assertEqual(
                int(r["targets"]),
                sum(
                    int(r[m])
                    for m in ("unchanged", "shifted", "different", "absent", "unknown")
                ),
            )
            self.assertGreaterEqual(int(r["fix_epoch"]), int(r["report_epoch"]))
        self.assertEqual(data["OFBIZ-2139"]["absent"], "1")
        self.assertEqual(data["JENA-1236"]["unchanged"], "1")
        streams = {
            (r["revision"], r["zone"], r["mode"]): r["observed"]
            for r in read("timestamp")
        }
        self.assertEqual(len(streams), 42)
        for zone in ("UTC", "GMT+03:00"):
            for mode in ("utc", "offset"):
                self.assertEqual(
                    streams["report_ancestor", zone, mode], "ParseException"
                )
                self.assertEqual(streams["parent", zone, mode], "ParseException")
                self.assertEqual(streams["fix", zone, mode], "2009-01-15T00:00:00Z")
            for mode in ("local", "sql", "day", "blank", "bad"):
                self.assertEqual(
                    streams["parent", zone, mode], streams["fix", zone, mode]
                )
