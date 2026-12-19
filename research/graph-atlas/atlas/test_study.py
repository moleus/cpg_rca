import gzip, json, math, unittest, zipfile
from pathlib import Path
from collections import Counter
from .report import by_key, read, hit


class Study(unittest.TestCase):
    def test_lineage(self):
        overlap = by_key("peer-overlap")
        self.assertEqual(overlap.keys(), by_key("external-pairs").keys())
        self.assertEqual(
            Counter(tuple(r.values())[2:] for r in overlap.values()),
            {("1",) * 5: 653, ("0",) * 5: 134},
        )
        pairs = by_key("reserve-pairs")
        self.assertEqual(len(pairs), 472)
        self.assertEqual(len({r["fix"] for r in pairs.values()}), 472)
        self.assertTrue(pairs.keys().isdisjoint(overlap))
        self.assertEqual(
            set(r["repo"] for r in pairs.values()),
            {p for p, sha in json.loads(Path("reserve.json").read_text()).values()},
        )
        comparisons = by_key("reserve-overlap")
        self.assertTrue(
            all(
                not comparisons[k]["source"] and not comparisons[k]["raw"]
                for k in pairs
            )
        )
        self.assertEqual(
            {k for k in pairs if comparisons[k]["words"]}, {"ATLAS-4571", "FLUME-2578"}
        )

    def test_regressions(self):
        r = by_key("producer-study")["STORM-3132"]
        self.assertEqual(
            [r[k] for k in ["prior", "retrieved", "visible", "priority"]],
            ["0", "1", "1", "1"],
        )
        for wave, issue in [("wave1", "STORM-3073"), ("dev", "FLINK-1453")]:
            r = by_key("substance-" + wave)[issue]
            self.assertTrue(int(r["gold"]) > 0 and not int(r["changed"]))
        for wave in ["dev", "wave1", "brokers", "ozone"]:
            self.assertTrue(all(r["agree"] == "1" for r in read("boundaries-" + wave)))

    def test_stage_accounting(self):
        for path in sorted(Path(".").glob("producer-*.zip")):
            name = path.stem.split("-", 1)[1]
            ranks = by_key(path.stem)
            stages = by_key("stages-" + name)
            self.assertEqual(stages.keys(), ranks.keys())
            waves = ["dev", "wave1"] if name == "study" else [name]
            with zipfile.ZipFile(path) as z:
                self.assertEqual(len(z.namelist()), len(ranks))
                count = 0
                for wave in waves:
                    with zipfile.ZipFile("remote-" + wave + ".zip") as base:
                        for f in base.namelist():
                            d = json.loads(gzip.decompress(base.read(f)))
                            e = json.loads(
                                gzip.decompress(
                                    z.read(f.replace("remote/", "producer/", 1))
                                )
                            )
                            k = d["issue"]
                            self.assertEqual(e["issue"], k)
                            r = ranks[k]
                            s = stages[k]
                            pool = e["values"]
                            self.assertTrue(d["features"].keys() <= pool.keys())
                            self.assertTrue(
                                all(
                                    len(v) == 23 and all(map(math.isfinite, v))
                                    for v in pool.values()
                                )
                            )
                            gold = set(d["gold"])
                            self.assertEqual(
                                len(gold & pool.keys()), int(r["retrieved"])
                            )
                            self.assertEqual(
                                int(r["visible"]),
                                int(any(pool[m][0] for m in gold & pool.keys())),
                            )
                            self.assertLessEqual(int(s["outside"]), int(s["strict"]))
                            self.assertLessEqual(int(s["prior"]), int(s["retrieved"]))
                            self.assertEqual(
                                int(s["producers"]), int(hit(r, "producers"))
                            )
                            for m in ("producers", "split"):
                                top = json.loads(r[m + "_top"])
                                self.assertEqual(len(set(top)), min(len(pool), 10))
                                self.assertTrue(set(top) <= pool.keys())
                                if hit(r, m):
                                    self.assertTrue(gold.intersection(top))
                            count += 1
                self.assertEqual(count, len(ranks))
            for r in read("scorecard-" + name):
                if r["group"] != "all" or r["scope"] not in [
                    "remote",
                    "off_stack",
                    "outside_frame_files",
                ]:
                    continue
                group = [
                    s
                    for s in stages.values()
                    if s["scope"] == "remote"
                    and (
                        r["scope"] == "remote"
                        or int(s["strict" if r["scope"] == "off_stack" else "outside"])
                    )
                ]
                self.assertEqual(len(group), int(r["n"]))
                for m in [
                    "prior",
                    "retrieved",
                    "sliced",
                    "producers",
                    "routes",
                    "substantive_display",
                ]:
                    self.assertEqual(sum(int(s[m]) for s in group), int(r[m]))

    def test_six_projects(self):
        stages = read("stages-storage") + read("stages-systems")
        group = [r for r in stages if int(r["strict"])]
        self.assertEqual(len(stages), 472)
        self.assertTrue(all(r["hypothesis"] for r in group))
        self.assertEqual(
            Counter(r["stage"] for r in group), {"retrieval": 21, "rank": 58, "hit": 19}
        )
        self.assertEqual(len(group), 98)
        self.assertEqual(sum(int(r["sliced"]) for r in group), 18)
        self.assertEqual(sum(int(r["retrieved"]) for r in group), 77)
        self.assertTrue(
            all(
                int(r["agree"])
                for w in ["systems", "storage"]
                for r in read("boundaries-" + w)
            )
        )
        next_pairs = by_key("next-pairs")
        self.assertEqual(len(next_pairs), 374)
        self.assertTrue(next_pairs.keys().isdisjoint(by_key("reserve-pairs")))
        overlap = by_key("next-overlap")
        self.assertFalse(
            any(overlap[k][t] for k in next_pairs for t in ["source", "raw", "words"])
        )

    def test_retry(self):
        data = read("retry")
        self.assertEqual(len(data), 32)
        for rev, expected in [("parent", ("error", "1")), ("fix", ("ok", "2"))]:
            rows = [
                r for r in data if r["revision"] == rev and r["case"] == "transient"
            ]
            self.assertEqual((rows[1]["result"], rows[1]["attempts"]), expected)
            self.assertEqual(rows[2]["result"], "ok")
