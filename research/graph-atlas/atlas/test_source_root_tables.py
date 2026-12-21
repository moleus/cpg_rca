"""Cross-check both Synapse exports against the independently archived eleventh wave."""

import csv
import unittest
from pathlib import Path


def table(path):
    with (Path(__file__).resolve().parents[1] / "whole" / "results" / path).open() as f:
        return list(csv.DictReader(f))


class SourceRootTables(unittest.TestCase):
    def test_inventory(self):
        old = {
            r["issue"]: r
            for r in table("eleventh/graphs.csv")
            if r["repo"] == "synapse" and r["view"] == "all"
        }
        self.assertEqual(len(old), 32)
        manifests = {}
        inventories = {}
        compilers = set()
        for mode in ("legacy", "coverage"):
            rows = table(f"source-roots/{mode}-graphs.csv")
            reports = table(f"source-roots/{mode}-changes.csv")
            self.assertEqual(len(reports), 32)
            self.assertEqual(sum(int(r["primary"]) for r in reports), 5)
            self.assertEqual({r["issue"] for r in reports}, old.keys())
            self.assertEqual({r["issue"] for r in rows}, old.keys())
            self.assertEqual({r["view"] for r in rows}, {"joined", "split"})
            self.assertEqual(
                len(rows), len({(r["issue"], r["view"], r["group"]) for r in rows})
            )
            hashes = {r["compiler"] for r in reports}
            self.assertEqual(len(hashes), 1)
            compilers.update(hashes)
            for view in ("joined", "split"):
                self.assertEqual(
                    sum(int(r["parsed"]) for r in rows if r["view"] == view), 87841
                )
            for r in rows:
                key = (r["issue"], r["view"], r["group"])
                self.assertEqual(manifests.setdefault(key, r["paths"]), r["paths"])
                self.assertEqual(
                    int(r["sourceInvocations"]),
                    sum(
                        int(r[col])
                        for col in (
                            "siteSource",
                            "siteOther",
                            "siteUncertain",
                            "unvisitedSites",
                        )
                    ),
                )
            self.assertEqual(len(manifests), len(rows))
            for report in reports:
                k = report["issue"]
                self.assertEqual(report["roots"], old[k]["roots_sha256"])
                self.assertEqual(report["manifest"], old[k]["manifest"])
                self.assertEqual(
                    report["inventory"], inventories.setdefault(k, report["inventory"])
                )
                (joined,) = [
                    r for r in rows if r["issue"] == k and r["view"] == "joined"
                ]
                split = [r for r in rows if r["issue"] == k and r["view"] == "split"]
                self.assertEqual(len(split), int(report["groups"]))
                for field in ("parsed", "methods", "sourceInvocations"):
                    self.assertEqual(
                        sum(int(r[field]) for r in split), int(joined[field])
                    )
                    self.assertEqual(joined[field], old[k][field])
                if mode == "legacy":
                    self.assertEqual(joined["graph"], old[k]["digest"])
                for label in ("all", "edit"):
                    for mode_name in ("expr", "values", "receiver", "bothcall"):
                        self.assertEqual(
                            int(report[label + "_unique"]),
                            sum(
                                int(report[f"{label}_{mode_name}_{change}"])
                                for change in ("kept", "lost", "gained", "neither")
                            ),
                        )
        self.assertEqual(len(compilers), 2)
