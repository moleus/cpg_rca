"""Small checks for python -Bm atlas.test_residual without application code."""

import csv
import io
import unittest

from .residual import assess, documents, positions, predict, query_terms


def fixture():
    rows, body = [], []
    for i in range(24):
        name = f"work{i}"
        code = (
            ("wrapped writer", "decode shape", "wrapped writer")[i] if i < 3 else "foo"
        )
        body.append(f'void {name}() {{ sink("{code}"); }}')
        rows.append(
            {
                "method": f"Encoder.java:{i + 1}-{i + 1} {name}",
                "production": "1",
                "id": str(i + 1),
                "prior_score": str(i / 100) if i else "",
                "all_role": str(int(i == 2)),
                "all_raw_exact": "5" if i == 1 else "-1",
                "all_deep_values": "-1",
            }
        )
    rows.append(dict(rows[0], id="u1", method="Missing.java:3-4 run"))
    files = {"Encoder.java": "\r\n".join(body).encode()}
    query = query_terms(["wrapped writer decode shape"], "decoy fix advice")
    return rows, files, query


class TestResidual(unittest.TestCase):
    def test_ties(self):
        self.assertEqual(positions({0: 0, 1: 0, 2: 5, 3: 5}), {0: 4, 1: 4, 2: 2, 3: 2})

    def test_inputs(self):
        q = query_terms(
            ["split scan"],
            "blame delta\nCaused by: p.FileException: shard\n at a.Frame.read(Row.java:6)",
        )
        self.assertNotIn("delta", q)
        self.assertEqual(q["shard"], 1)
        self.assertEqual(q["frame"], 0.4)
        self.assertEqual(q["scan"], 1)

    def test_routes(self):
        rows, files, query = fixture()
        pred = predict(rows, files, query)
        rank, evidence, n, shared = pred
        self.assertEqual((n, shared), (24, 2))
        self.assertEqual(set(evidence["plain"]), {0, 1})
        self.assertLess(evidence["residual"][0], evidence["plain"][0])
        self.assertGreater(evidence["joint"][1], evidence["residual"][1])
        self.assertEqual(len(evidence["rotated"]), 2)
        self.assertEqual(rank["initialized"][0], 25)
        self.assertEqual(rank["initialized"][24], 25)
        self.assertLessEqual(rank["joint"][1], 10)
        self.assertTrue(all(len(x) == 25 for x in rank.values()))
        ref = {
            "issue": "A",
            "repo": "x",
            "unique": 1,
            "outside": 1,
            "pool": 25,
            "mapped": 1,
            "initialized": 23,
        }
        out = assess(
            "A", rows, {rows[1]["method"]}, pred, ref, csv.writer(io.StringIO())
        )
        self.assertEqual(out["joint_targets"], 1)
        self.assertEqual(out["joint_entries"], 2)

    def test_collision(self):
        rows, files, query = fixture()
        rows.append(dict(rows[0], id="26"))
        docs, _ = documents(rows, files, query)
        self.assertFalse({0, 24, 25} & docs.keys())

    def test_empty(self):
        rows, files, _ = fixture()
        rank, _, _, _ = predict(rows, files, {})
        self.assertTrue(all(rest == rank["initialized"] for rest in rank.values()))

    def test_reject_bad_span(self):
        rows, files, query = fixture()
        rows[1]["method"] = "Encoder.java:2-400 run"
        with self.assertRaises(ValueError):
            documents(rows, files, query)


if __name__ == "__main__":
    unittest.main()
