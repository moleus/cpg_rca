"""Reconcile both locked bases and issue complete unlabelled ranking receipts."""
import csv
import lzma
import sys
from collections import defaultdict
from itertools import groupby
from pathlib import Path

import numpy as np

from choice import HEADER, worst
from routes_extract import RESULTS, LINE, OUT, WAVES, keyed, panel, read, sha, write

BASES = ("registered","initialized")
DECISIONS = ("predicate","forwarded","argument")
DELIVERY = ("carried","inline","field","parameter","local")
ARMS = ("base",*(f"{a}_{v}" for a in DECISIONS for v in ("p3","p4","both")),
        *DELIVERY,"primary","combined")


def variants(points):
    for kind in DECISIONS:
        for mode in ("p3","p4","both"):
            members = set()
            for r in points:
                if mode!="both" and mode!="p"+r["mode"]:
                    continue
                match = (r["kind"]=="predicate" and int(r["returns"])>=2) if kind=="forwarded" else r["kind"]==kind
                if match:
                    members.add(r["id"])
            yield kind+"_"+mode,members
    for kind in DELIVERY:
        yield kind,{r["id"] for r in points if r["mode"]=="4" and r["kind"]==kind}


def tiers(points,eligible):
    raw = {"base":set(),**dict(variants(points))}
    raw["primary"] = raw["carried"]|raw["inline"]
    raw["combined"] = raw["primary"]|raw["predicate_both"]
    assert tuple(raw)==ARMS
    return {k:v&eligible for k,v in raw.items()}


def promote(base,tier):
    assert base.shape==tier.shape and np.isfinite(base).all()
    if not tier.any():
        return base
    return len(base)*tier.astype(float)-worst(base)


def record(model,arm,v,n):
    cutoff = np.partition(v,-10)[-10] if len(v)>=10 else -np.inf
    return dict(model=model,arm=arm,promoted=n,ahead=int((v>cutoff).sum()),tied=int((v==cutoff).sum()),
                cutoff=float(cutoff),scores=sha(v.astype("<f8").tobytes()))


def batches(w,keys):
    with lzma.open(RESULTS/w/"methods.tsv.xz","rt") as f:
        reader = csv.reader(f,delimiter="\t")
        assert next(reader)==HEADER
        for key,part in groupby(reader,lambda r:r[0]):
            if key in keys:
                yield key,list(part)


def bases(cache,w,k,rows,audit,known):
    with np.load(cache/w/(k+".npz"),allow_pickle=False) as f:
        out = {m:f[m] for m in BASES}
    prior = np.array([float(r[4] or 0.) for r in rows])
    assert np.array_equal(prior,out["initialized"])
    order = sha("".join("\t".join(r[:3])+"\n" for r in rows).encode())
    assert audit["wave"]==w and audit["order"]==order and int(audit["pool"])==len(rows)
    for m,v in out.items():
        old = known[k,m]
        assert old["status"]=="ok" and old["wave"]==w and v.shape==(len(rows),)
        receipt = record(m,"base",v,0)
        assert all(str(receipt[c])==old[c] for c in ("ahead","tied","scores","promoted"))
    return out,order


def reference():
    prior = {(r["issue"],r["model"]):r for r in read(LINE/"receipts.csv") if r["arm"]=="base"}
    assert len(prior)==476
    return keyed(LINE/"audit.csv"),prior


def collect(cache):
    archive = panel()
    audited,known = reference()
    source = keyed(OUT/"inventory.csv")
    assert set(archive)==set(source)==set(audited)
    witnesses = defaultdict(list)
    for r in read(OUT/"witnesses.csv"):
        witnesses[r["issue"]].append(r)
    receipts,links,checks = [],[],[]
    for w in WAVES:
        keys = {k for k,s in archive.items() if s["wave"]==w}
        graph = {r["issue"]:r for r in read(RESULTS/w/"graphs.csv") if r["view"]=="all"}
        for k,rows in batches(w,keys):
            keys.remove(k)
            g = source[k]
            assert g["graph"]==graph[k]["digest"] and g["compressed"]==graph[k]["sha256"]
            assert archive[k]["manifest"]==graph[k]["manifest"]
            ids = {r[1]:i for i,r in enumerate(rows)}
            n = int(g["methods"])
            assert n<=len(rows)==len(ids)
            assert all(r[1]==str(i+1) for i,r in enumerate(rows[:n]))
            assert all(r[1].startswith("u") for r in rows[n:])
            assert sha("".join(r[1]+"\t"+r[2]+"\n" for r in rows[:n]).encode())==g["order"]
            assert sha("".join(r[1]+"\t"+r[15]+"\n" for r in rows[:n]).encode())==g["roles"]
            points = witnesses.pop(k,[])
            eligible = {r[1] for r in rows[:n] if r[3]=="1" and r[15]=="0"}
            scores,order = bases(cache,w,k,rows,audited[k],known)
            checks.append(dict(wave=w,issue=k,candidate_order=order,pool=len(rows),unmatched=len(rows)-n,
                               eligible=len(eligible),previous_error=audited[k]["error"]))
            for p in points:
                r = rows[ids[p["id"]]]
                assert r[15]==p["role"]
                links.append(dict(wave=w,issue=k,mode=p["mode"],tip=p["tip"],kind=p["kind"],
                                  id=p["id"],production=r[3],role=r[15],accepted=int(r[1] in eligible)))
            for arm,marked in tiers(points,eligible).items():
                mask = np.zeros(len(rows),bool)
                for idx in marked:
                    mask[ids[idx]]=True
                assert int(mask.sum())==len(marked)
                for m,base in scores.items():
                    vector = promote(base,mask)
                    receipts.append(dict(wave=w,issue=k,**record(m,arm,vector,len(marked)),
                                         ids=" ".join(sorted(marked,key=int))))
        assert not keys,w
        print(w,len(checks),flush=True)
    assert not witnesses and len(checks)==238 and len(receipts)==238*len(ARMS)*2
    return {"candidates":checks,"accepted":links,"scores":receipts}


if __name__=="__main__":
    assert __debug__ and len(sys.argv)==2
    for name,rows in collect(Path(sys.argv[1])).items():
        dest = OUT/(name+".csv")
        if not dest.exists():
            write(dest,rows)
        assert read(dest)==[{k:str(v) for k,v in r.items()} for r in rows]
        print(name,len(rows))
