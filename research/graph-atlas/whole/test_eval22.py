"""Preflight the staged direct ownership and the decision boundary on synthetic records."""
import unittest
from atlas.edit_owners import file_labels
from whole import evaluate22 as e


def case(hit):
    fields = dict(repo="A", mapped=hit)
    for name in e.ORDERS:
        fields[name + "_hit"] = hit
        fields["old_" + name] = 10
    return fields


class Evaluation(unittest.TestCase):
    def test_wave(self):
        spans = {"ctor": (1, 100), "apply": (40, 75)}
        for wave in ("twentieth", "twentysecond"):
            self.assertEqual(file_labels(wave, spans, "@@ -50,1 +50,1 @@"), ({"apply"}, {"ctor"}))

    def test_distinct_baselines(self):
        row = case(0)
        row["registered_hit"] = row["common_hit"] = 1
        result = next(r for r in e.results("primary",[row]) if r["model"]=="common")
        self.assertEqual((result["gained"], result["vs_registered_gained"]), (1,0))
        self.assertEqual((result["need"], result["shortfall"]), (1,0))

    def test_primary(self):
        for rows, expected in (([], ""), ([case(1)] * 4 + [case(0)], 1), ([case(1)] * 3 + [case(0)], 0)):
            primary = list(e.results("primary", rows))
            self.assertEqual(len(primary), 7)
            for summary in primary:
                self.assertEqual(summary["pass80"], expected if summary["model"] == "common" else "")
                self.assertEqual(summary["unmapped"], int(bool(rows)))
                self.assertEqual(summary["shortfall"], "" if not rows else 1 - expected)
            self.assertTrue(all(r["pass80"] == "" for r in e.results("including_repeats", rows)))


if __name__ == "__main__":
    unittest.main(argv=["synthetic"])
