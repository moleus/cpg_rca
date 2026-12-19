import json, unittest
from collections import Counter
from .report import by_key, read
from .sets import fifth_projects, collection


class Origins(unittest.TestCase):
    def test_denominators(self):
        old = by_key("mechanism-dev")
        scan = by_key("rescan-flink") | by_key("rescan-zookeeper")
        audit = by_key("origins-flink") | by_key("origins-zookeeper")
        self.assertEqual(len(old), 271)
        self.assertEqual(old.keys(), audit.keys())
        self.assertEqual(scan.keys(), audit.keys())
        for k, r in audit.items():
            self.assertEqual(r["scope"], old[k]["scope"])
            self.assertEqual(r["reason"] == "original", bool(int(old[k]["anchors"])))
            self.assertEqual(int(r["methods"]), len(json.loads(r["names"])))
            self.assertEqual(int(r["nearest"]) >= 0, int(r["targets"]) > 0)
            if r["reason"] == "console_literal":
                self.assertTrue(scan[k]["path"].endswith("/CliStrings.java"))
                self.assertGreater(int(r["methods"]), 0)
        self.assertEqual(
            sum(r["reason"] == "console_literal" for r in audit.values()), 31
        )
        self.assertEqual(audit["ZOOKEEPER-4843"]["methods"], "0")
        self.assertEqual(audit["ZOOKEEPER-1069"]["reason"], "other_level")
        self.assertTrue(all(r["reason"] != "unverified" for r in audit.values()))

    def test_sources(self):
        pairs = by_key("fifth-pairs")
        self.assertEqual(
            Counter(r["repo"] for r in pairs.values()),
            {
                "felix-dev": 119,
                "jackrabbit": 45,
                "syncope": 20,
                "james-project": 13,
                "tika": 14,
                "qpid-jms": 4,
            },
        )
        self.assertTrue(all(collection(p) == "fifth" for p in fifth_projects))
        check = by_key("fifth-overlap")
        self.assertEqual(
            [
                k
                for k in pairs
                if any(check[k][col] for col in ("raw", "words", "source"))
            ],
            ["SYNCOPE-103"],
        )
        for r in read("fifth-lineage"):
            self.assertFalse(
                any(int(r[f]) for f in ("issues", "revisions", "projects", "digests"))
            )
