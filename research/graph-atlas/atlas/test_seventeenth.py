"""Small unlabelled controls for the locked seventeenth orchestration."""
import hashlib
import unittest
from unittest.mock import patch

import numpy as np

from . import seventeenth_predict as predict
from .seventeenth_check import sources
from .seventeenth_evaluate import summaries

OBS = dict(logs=["generic condition"], headers=[], frames=[], extra=[])
ROWS = [["fixture",str(i),f"method{i}",str(int(i!=4))] for i in range(1,5)]
BASE = dict(initialized=np.array([9.,2.,2.,0.]), fusion=np.array([1.,2.,2.,0.]))


class Checks(unittest.TestCase):
    def test_registration(self):
        predict.check_lock()
        self.assertEqual(len(sources()),81)
        with patch.object(predict,"DIGEST","0"*64):
            with self.assertRaises(RuntimeError):
                predict.check_lock()

    def test_no_trigger(self):
        with patch.object(predict.rules,"compiler",side_effect=AssertionError):
            scores,channels,meta,marks,extra = predict.apply(ROWS,BASE,{},OBS,None)
        self.assertEqual(list(scores),list(predict.MODELS))
        self.assertEqual(meta["trigger"],0)
        self.assertEqual(channels["matrix"],hashlib.sha256(bytes(32)).hexdigest())
        self.assertFalse(marks or extra)
        for key in ("field","dispatch","clause","union"):
            np.testing.assert_array_equal(scores[key],scores["registered"])
        for name in ("summary","description","fix","id","title","issue","label","patch","test"):
            with self.assertRaises(ValueError):
                predict.apply(ROWS,BASE,{},OBS | {name:[]},None)

    def test_maximum_before_prior(self):
        obs = OBS | {"headers":["NullPointerException"],"frames":["sample.Probe.read(Probe.java:4)"]}
        n,order = predict.inventory(ROWS)
        inventory = dict(paths=1,methods=n,visited=n,order=order)
        worker = dict(inventory=inventory,counts={},marks=[
            dict(id=1,kind="dispatch",tier=1,production=1),
            dict(id=1,kind="field",tier=2,production=1),
            dict(id=3,kind="producer",tier=2,production=1),
            dict(id=4,kind="dispatch",tier=2,production=0)])
        with patch.object(predict.rules,"compiler",return_value=worker):
            scores,_,info,_,_ = predict.apply(ROWS,BASE,{"one":b""},obs,None)
            self.assertEqual((info["pool"],info["tier1"],info["tier2"]),(4,0,2))
            self.assertEqual(np.argsort(-scores["union"]).tolist(),[2,0,1,3])
            self.assertEqual(scores["field"][1],scores["field"][2])
            self.assertTrue(scores["dispatch"][0]>scores["dispatch"][3])
            inventory["order"] = "broken"
            with self.assertRaises(AssertionError):
                predict.apply(ROWS,BASE,{"one":b""},obs,None)

    def test_denominators(self):
        sample = [dict.fromkeys(predict.MODELS,10) | dict(repo="a",unique=1,outside=0),
                  dict.fromkeys(predict.MODELS,0) | dict(repo="b",unique=1,outside=0)]
        stats = {(r["group"],r["model"]):r for r in summaries(sample)}
        row = stats["primary","union"]
        self.assertEqual((row["reports"],row["need"],row["hits"],row["reaches_threshold"]),(2,2,1,0))
        self.assertEqual(stats["outside","union"]["reaches_threshold"],"")
        self.assertEqual(stats["outside","union"]["fraction"],"")
