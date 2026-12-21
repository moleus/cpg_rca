"""Small controls for routing, denominators, missing labels and tie handling."""
import unittest
from unittest.mock import patch

import numpy as np

from atlas import intake18_predict as p
from atlas.intake18_evaluate import META, assess, summaries


class Controls(unittest.TestCase):
    def test_registration(self):
        with patch.dict("os.environ", {"ATLAS_INTAKE":"eighteenth"}):
            p.check_lock()
            with patch.object(p,"DIGEST","0"*64), self.assertRaises(RuntimeError):
                p.check_lock()

    def test_inputs(self):
        obs = dict(logs=["generic condition"], headers=[], frames=[], extra=[])
        rows = [["", str(i+1), "name"+str(i), "1"]+["0"]*(len(p.choice.HEADER)-4) for i in range(3)]
        bases = dict(initialized=np.ones(3), fusion=np.ones(3))
        with patch.object(p.transfer, "predict", return_value=bases), patch.object(
                p.rules, "compiler", side_effect=AssertionError):
            vectors, _, info, _, _ = p.apply(rows,None,None,{},obs,None)
            self.assertEqual(tuple(vectors), p.MODELS)
            self.assertEqual(info["two"] + info["isolated"] + info["trigger"], 0)
            for name in ("family","summary","issue","label","description","id","fix","test"):
                with self.assertRaises(ValueError):
                    p.apply(rows,None,None,{},obs | {name:[]},None)
            rows[0][0] = "ACE-1"
            with self.assertRaises(AssertionError):
                p.apply(rows,None,None,{},obs,None)

    def test_missing_and_tied(self):
        names = ["same","same"]+list("abcdefghi")
        ref = dict.fromkeys(META,0) | dict(repo="ace",gold=1,pool=11,initialized=0)
        vector = names,dict.fromkeys(p.MODELS,np.ones(11)),list(map(str,range(11)))
        record, ranks, edits = assess("ACE-1", vector, ref, {"same"})
        self.assertFalse(edits or any(r["top10"] for r in ranks))
        self.assertEqual(record["isolated"],0)
        ref.update(mapped=1,initialized=11)
        record, ranks, edits = assess("ACE-1", vector, ref, {"a"})
        self.assertEqual(edits[0]["union"],11)
        self.assertTrue(all(r["rank"] == r["tied"] == 11 and not r["top10"] for r in ranks))

    def test_arms(self):
        def row(i):
            return dict.fromkeys(p.MODELS,0) | dict(issue=str(i),family="related",repo="repo",
                    unique=1, outside=0, union=(10 if i==0 else 0), isolated=(10 if i>0 else 0))
        data = {(r["family"],r["group"],r["model"]):r for r in summaries([row(i) for i in range(5)])}
        self.assertEqual(len(data),81)
        for key in ("separate","related","disjoint"):
            r = data[key,"outside","isolated"]
            self.assertEqual((r["fraction"],r["need"],r["reaches_threshold"]), ("","",""))
        self.assertEqual(data["separate","primary","isolated"]["reports"],0)
        r = data["disjoint","unique","isolated"]
        self.assertEqual((r["need"],r["gains"],r["losses"],r["reaches_threshold"]),(4,4,1,1))


if __name__=="__main__":
    unittest.main()
