"""Portable per-candidate evidence without names, Jira descriptions or source text.

Run from research/graph-atlas with python3 -Bm whole.order20. The binary file is
a single XZ stream. Reports follow receipts.csv. For each, the payload is two
little-endian signed int32 depth vectors of length methods, a byte per pool row
(production*4 + role), and two little-endian int32 pool-length rank vectors.
Rank and depth hashes refer to the uncompressed original arrays in the receipts.
"""
import csv
import hashlib
from itertools import groupby
import lzma
from pathlib import Path
import sys
import numpy as np

ROOT=Path("whole/results/twentieth")
OUT=ROOT/"orders.xz"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def records():
    with (ROOT/"receipts.csv").open() as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==78 and len({r["issue"] for r in rows})==39
    for a,b in zip(rows[::2],rows[1::2],strict=True):
        assert a["model"]=="registered" and b["model"]=="distant"
        for k in ("issue","candidate_order","methods","pool","distances","stream","priority"):
            assert a[k]==b[k]
        yield a,b


def pack(dest):
    assert (dest/"replay.commit").read_text().strip()==sys.argv[3]
    assert not OUT.exists()
    stage=OUT.with_suffix(".writing")
    with lzma.open(ROOT/"methods.tsv.xz","rt") as f,lzma.open(stage,"wb",preset=3) as out:
        r=csv.reader(f,delimiter="\t")
        columns=next(r)
        assert columns[15]=="all_role" and columns[3]=="production"
        for (k,rows),(a,b) in zip(groupby(r,lambda t:t[0]),records(),strict=True):
            assert k==a["issue"]
            attrs=bytearray()
            h=hashlib.sha256()
            for row in rows:
                h.update(("\t".join(row[:3])+"\n").encode())
                attrs.append(4*int(row[3])+int(row[15]))
            assert h.hexdigest()==a["candidate_order"] and len(attrs)==int(a["pool"])
            with np.load(dest/"reproduced"/(k+".npz"),allow_pickle=False) as io:
                out.write(io["depth"].astype("<i4").tobytes())
                out.write(attrs)
                for name in ("registered","distant"):
                    out.write(io[name].astype("<i4").tobytes())
    verify(stage)
    stage.replace(OUT)


def last(v):
    _,index,counts=np.unique(-v,return_inverse=True,return_counts=True)
    return counts.cumsum()[index]


def verify(path):
    ncases=total=0
    with lzma.open(path,"rb") as f:
        for a,b in records():
            n,m=int(a["pool"]),int(a["methods"])
            assert 0<m<=n
            data=f.read(8*m)
            assert sha(data)==a["distances"]
            depth=np.frombuffer(data,"<i4").reshape(2,m)
            assert np.all((depth==-1)|(depth>0))
            attrs=np.frombuffer(f.read(n),"u1")
            assert len(attrs)==n and np.all(attrs<=7)
            eligible=np.zeros(n,dtype=bool)
            eligible[:m]=(attrs[:m]==4)&((depth[0]==-1)|(depth[0]>=3))
            assert eligible.sum()==int(a["priority"])
            base,other=[np.frombuffer(f.read(4*n),"<i4").astype("<i8") for _ in range(2)]
            for rank,rec in ((base,a),(other,b)):
                assert len(rank)==n and sha(rank.tobytes())==rec["worst"]
                assert np.array_equal(last(-rank),rank)
                if n>=10:
                    edge=np.partition(rank,9)[9]
                    assert int((rank<edge).sum())==int(rec["ahead"])
                    assert int((rank==edge).sum())==int(rec["tied"])
            distant=eligible.astype(np.int64)*n-base
            assert sha(distant.astype("<f8").tobytes())==b["scores"]
            assert np.array_equal(last(distant),other)
            total+=n
            ncases+=1
        assert not f.read(1)
    assert ncases==39
    print("verified",ncases,"cases",total,"candidates",2*ncases,"orders")


if __name__=="__main__":
    assert __debug__
    if len(sys.argv)>1:
        assert sys.argv[1]=="pack" and len(sys.argv)==4
        pack(Path(sys.argv[2]))
    verify(OUT)
