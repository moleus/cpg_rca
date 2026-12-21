import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import body_rank
import choice
import numpy as np
import transfer
from test_choice import sample


class Transfer(unittest.TestCase):
    def test_choice(self):
        tied = dict.fromkeys(transfer.ARMS, "10")
        self.assertEqual(transfer.choose([tied])[0], "supplied")
        records = [tied, {**dict.fromkeys(tied, "0"), "mass": "10", "flow": "11"}]
        winner, totals = transfer.choose(records)
        self.assertEqual(winner, "mass")
        self.assertEqual(totals["flow"], 1)
        self.assertEqual(totals["mass"], 2)
        with self.assertRaises(ValueError):
            transfer.choose([])

    def test_receipt(self):
        rows = [list(map(str, r)) for r in sample()]
        _, prior, graph, cols, _ = choice.matrix(rows)
        terms = np.arange(15).reshape(3, 5)
        fields, body = body_rank.features(rows, prior, terms)
        weights = {
            k: (cols, np.ones(graph.shape[1])) for k in ("flow", "mass", "boundary")
        }
        for k in ("body_mass", "body_boundary"):
            weights[k] = (fields, np.ones(body.shape[1]))
        scores = transfer.predict(rows, terms, weights)
        np.testing.assert_equal(scores["supplied"], [0.25, 0.5, 0.1])
        reverse = transfer.predict(rows[::-1], terms[::-1], weights)
        for k in transfer.ARMS:
            np.testing.assert_allclose(scores[k], reverse[k][::-1])
        receipts = list(transfer.receipt("X", rows, scores))
        self.assertEqual(len(receipts), len(transfer.ARMS))
        self.assertTrue(all("target" not in r and "gold" not in r for r in receipts))
        changed = list(transfer.receipt("X", rows[::-1], scores))
        self.assertNotEqual(
            changed[0]["candidate_order"], receipts[0]["candidate_order"]
        )
        scores["supplied"][1] = 0.75
        mutated = next(transfer.receipt("X", rows, scores))
        self.assertNotEqual(mutated["scores"], receipts[0]["scores"])
        weights["flow"] = (cols[::-1], weights["flow"][1])
        with self.assertRaises(ValueError):
            transfer.predict(rows, terms, weights)

    def test_ties_across_boundary(self):
        scores = np.array([3.0] * 9 + [1.0] * 2)
        rows = [["X", str(i), "candidate"] for i in range(len(scores))]
        receipt = next(transfer.receipt("X", rows, {"flow": scores}))
        self.assertEqual((receipt["ahead"], receipt["tied"]), (9, 2))
        self.assertEqual(choice.place(scores, scores == 1), 11)

    def test_policy(self):
        with (
            tempfile.TemporaryDirectory() as work,
            patch.object(transfer, "ROOT", Path(work)),
        ):
            records = [
                {"issue": str(i), **dict.fromkeys(transfer.ARMS, 1)} for i in range(79)
            ]
            path = Path(work) / "development.csv"
            choice.save(path, records)
            for family in transfer.FAMILIES:
                weight = Path(work) / family / "future" / "weights.csv"
                weight.parent.mkdir(parents=True)
                weight.write_text("a")
            with patch.object(transfer, "cohort", return_value=transfer.indexed(path)):
                policy = transfer.register(path)
                (path.parent / "policy.json").write_text(json.dumps(policy))
                weight.write_text("b")
                with self.assertRaisesRegex(ValueError, "weights changed"):
                    transfer.run("seal", None, path.parent)
