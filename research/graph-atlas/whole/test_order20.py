"""Portable replay checks including cutoff ties and unmatched candidates."""
import csv
import lzma
from pathlib import Path
import tempfile
from unittest.mock import patch
import unittest
import numpy as np
from whole import order20 as o


class Packed(unittest.TestCase):
    def test_orders(self):
        base=np.array([1,3,3,5,5,6,7,8,11,11,11,12],dtype="<i8")
        depth=np.full((2,11),-1,dtype="<i4")
        depth[0,:3]=[1,2,3]
        flags=np.full(len(base),4,dtype="u1")
        flags[3]=5
        flags[4]=0
        priority=np.array([0,0,1,0,0,1,1,1,1,1,1,0])
        score=len(base)*priority-base
        other=o.last(score).astype("<i8")
        rows=[]
        for i in range(39):
            for m,rank in (("registered",base),("distant",other)):
                t=np.sort(rank)[9]
                rows.append(dict(issue=str(i),model=m,methods=11,pool=12,priority=priority.sum(),stream="",candidate_order="",
                                 distances=o.sha(depth.tobytes()),worst=o.sha(rank.tobytes()),ahead=(rank<t).sum(),
                                 tied=(rank==t).sum(),scores=o.sha(score.astype("<f8").tobytes())))
        block=depth.tobytes()+flags.tobytes()+base.astype("<i4").tobytes()+other.astype("<i4").tobytes()
        with tempfile.TemporaryDirectory() as d,patch.object(o,"ROOT",Path(d)):
            with (Path(d)/"receipts.csv").open("w") as f:
                w=csv.DictWriter(f,fieldnames=rows[0])
                w.writeheader()
                w.writerows(rows)
            out=Path(d)/"data.xz"
            data=bytearray(block*39)
            out.write_bytes(lzma.compress(data))
            o.verify(out)
            data[-1]^=1
            out.write_bytes(lzma.compress(data))
            with self.assertRaises(AssertionError):
                o.verify(out)
