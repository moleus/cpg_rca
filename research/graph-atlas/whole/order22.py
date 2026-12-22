"""Public verification of seven worst-tie orders, without names or texts.

In receipt order each snapshot consists of two little-endian int32 method-depth
vectors followed by seven little-endian int32 candidate-rank vectors. Verify
rank hashes after widening to the scorer's int64 representation.
"""
import gzip
from hashlib import sha256
from itertools import groupby
import lzma
from pathlib import Path
import re
import sys
import numpy as np
from whole.fit_audit import ROOT,table,indexed,save

OUT=ROOT/"twentysecond"
ARCHIVE=OUT/"orders.xz"
ORDERS=("registered","distant","contract","rotated","specific","commonShift","common")


def digest(value):
    return sha256(value).hexdigest()


def receipts():
    rows=table(OUT/"receipts.csv")
    body=indexed(table(OUT/"body.csv"))
    graphs=indexed([r for r in table(OUT/"graphs.csv") if r["view"]=="all"])
    assert len(rows)==70 and len(body)==10 and body.keys()==graphs.keys()
    check=set()
    for k,part in groupby(rows,lambda r:r["issue"]):
        assert k not in check
        check.add(k)
        block=list(part)
        assert tuple(r["model"] for r in block)==ORDERS
        b,g=body[k],graphs[k]
        m,n=int(g["methods"]),int(b["rows"])
        assert b["parent"]==g["parent"] and b["manifest"]==g["manifest"]
        assert int(b["files"])==int(g["parsed"])
        assert 0<m<=n and n-m==int(b["without_declaration"])
        for r in block:
            for field in ("scores","candidate_order","stream","support","distances","worst"):
                assert re.fullmatch("[a-f0-9]{64}",r[field])
            for field in ("priority","stream","triggers","marked","scanned","invalid","support","distances"):
                assert r[field]==block[0][field]
            assert r["candidate_order"]==b["order"] and int(r["methods"])==m and int(r["pool"])==n
            assert 0<=int(r["triggers"])<=7 and 0<=int(r["priority"])<=m
            assert 0<=int(r["marked"])<=int(r["scanned"])<=m
            assert 0<=int(r["invalid"])<=m-int(r["scanned"])
            if not int(r["triggers"]):
                assert int(r["scanned"])==int(r["invalid"])==0
            a,t=int(r["ahead"]),int(r["tied"])
            if n>=10:
                assert 0<=a<10<=a+t<=n
            else:
                assert (a,t)==(n,0)
        yield k,m,n,block
    assert check==body.keys()


def validate(r,v,n):
    assert v.shape==(n,) and v.min()>=1 and v.max()<=n
    assert digest(v.astype("<i8").tobytes())==r["worst"]
    values,count=np.unique(v,return_counts=True)
    assert np.array_equal(values,count.cumsum())
    a=int(r["ahead"])
    t=int(r["tied"])
    if n>=10:
        cutoff=np.partition(v,9)[9]
        assert int((v<cutoff).sum())==a and int((v==cutoff).sum())==t and int(cutoff)==a+t
    assert int((v<=10).sum())==(a+t if a+t<=10 else a)


def arrays(path=ARCHIVE):
    with lzma.open(path,"rb") as f:
        for k,m,n,block in receipts():
            d=np.frombuffer(f.read(8*m),dtype="<i4").reshape(2,m)
            assert digest(d.tobytes())==block[0]["distances"] and np.all((d==-1)|(d>0))
            ranks={}
            for r in block:
                v=np.frombuffer(f.read(n*4),dtype="<i4")
                validate(r,v,n)
                ranks[r["model"]]=v
            yield k,d,ranks
        assert not f.read(1)


def pack(private,revision):
    assert (private/"replay.commit").read_text().strip()==revision and len(revision)==40
    tmp=ARCHIVE.with_suffix(".writing")
    with lzma.open(tmp,"wb",preset=5) as out:
        for k,m,n,block in receipts():
            with gzip.open(private/"graphs-all"/(k+".all.tsv.gz"),"rb") as f:
                assert sha256_file(f)==block[0]["stream"]
            with np.load(private/"reproduced"/(k+".npz"),allow_pickle=False) as data:
                assert set(data.files)==set(ORDERS)|{"depth"}
                depth=data["depth"]
                assert depth.shape==(2,m) and digest(depth.astype("<i4").tobytes())==block[0]["distances"]
                out.write(depth.astype("<i4").tobytes())
                for r in block:
                    v=data[r["model"]]
                    validate(r,v,n)
                    out.write(v.astype("<i4").tobytes())
    assert sum(1 for _ in arrays(tmp))==10
    if ARCHIVE.exists():
        with tmp.open("rb") as a, ARCHIVE.open("rb") as b:
            assert sha256_file(a)==sha256_file(b)
    tmp.replace(ARCHIVE)


def sha256_file(f):
    h=sha256()
    for raw in iter(lambda:f.read(1024*1024),b""):
        h.update(raw)
    return h.hexdigest()


def verify(private):
    seen=set()
    for k,m,n,block in receipts():
        with gzip.open(private/"graphs-all"/(k+".all.tsv.gz"),"rb") as f:
            assert sha256_file(f)==block[0]["stream"]
        with np.load(private/"reproduced"/(k+".npz"),allow_pickle=False) as data:
            assert set(data.files)==set(ORDERS)|{"depth"}
            depth=data["depth"]
            assert depth.shape==(2,m) and np.all((depth==-1)|(depth>0))
            assert digest(depth.astype("<i4").tobytes())==block[0]["distances"]
            for row in block:
                validate(row,data[row["model"]],n)
                seen.add((k,row["model"]))
    assert len(seen)==70
    print("verified",len(seen),"replayed orders and full stream hashes")


def main():
    if len(sys.argv)==3 and sys.argv[1]=="verify":
        verify(Path(sys.argv[2]))
        return
    if len(sys.argv)>1 and sys.argv[1]=="pack":
        pack(Path(sys.argv[2]),sys.argv[3])
    elif sys.argv[1:]!=["receipts"]:
        assert len(sys.argv)==1 and sum(1 for _ in arrays())==10
    summaries=[]
    data=list(receipts())
    for i,name in enumerate(ORDERS):
        rows=[block[i] for k,m,n,block in data]
        overflow=[r for r in rows if int(r["ahead"])+int(r["tied"])>10]
        summaries.append(dict(model=name,reports=len(rows),candidates=sum(n for k,m,n,b in data),
            methods=sum(m for k,m,n,b in data),straddling=len(overflow),
            slots_lost=sum(10-int(r["ahead"]) for r in overflow),
            fewer_than_ten=sum(n<10 for k,m,n,b in data)))
    print("verified",len(data),"reports",len(data)*len(ORDERS),"orders",summaries[0])
    if sys.argv[1:]!=["receipts"]:
        save(OUT/"cutoff-ties.csv",summaries)


if __name__=="__main__":
    assert __debug__
    main()
