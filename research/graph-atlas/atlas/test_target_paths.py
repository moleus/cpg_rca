import csv
import gzip
import unittest
from pathlib import Path

from .target_paths import production_for


class TargetPolicy(unittest.TestCase):
    def test_selective(self):
        def java(path):
            return path.endswith(".java")

        new = production_for("future", java)
        old = production_for("twelfth", java)
        for path in ["src/it/A.java", "mod/src/it/pkg/Service.java"]:
            self.assertTrue(old(path))
            self.assertFalse(new(path))
        self.assertTrue(new("src/main/java/it/Visit.java"))
        self.assertTrue(new("src/items/Foo.java"))
        self.assertFalse(new("src/main/resources/a.txt"))
        for path in ["tck20/src/java/query/VariableInResult.java", "mod/tck/src/java/A.java"]:
            self.assertTrue(production_for("thirteenth", java)(path))
            self.assertFalse(new(path))
        self.assertTrue(new("exectck/src/main/java/Enhance.java"))
        self.assertTrue(new("tck20/src/main/java/Tool.java"))

    def test_inventory(self):
        with open("results/target-inventory.csv") as f:
            expected = list(csv.DictReader(f))
        for row in expected:
            if row["group"] != "intake":
                continue
            wave = row["wave"]
            folder = Path("whole/results") / wave
            with gzip.open(folder / "targets.tsv.gz", "rt") as source:
                files = [
                    r["method"].rsplit(":", 1)[0]
                    for r in csv.DictReader(source, delimiter="\t")
                ]
            old = production_for(wave, bool)
            new = production_for("future", bool)
            self.assertEqual(sum(map(old, files)), int(row["gold"]))
            self.assertEqual(sum(map(new, files)), int(row["kept"]))


if __name__ == "__main__":
    unittest.main()
