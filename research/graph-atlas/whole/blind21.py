"""Issue seven full orders for intake 21. Do not import the ticket/label loaders."""
import csv
import gzip
import hashlib
import io
import json
import lzma
import os
from itertools import groupby
from pathlib import Path
import subprocess
import sys
import numpy as np
from threadpoolctl import threadpool_limits

from atlas.distance_replay import recover
from atlas.sixteenth_predict import expanded,score
from atlas.target_paths import production_for
from atlas.twentieth_policy import apply
from atlas.state_links import ARMS, combine
from whole import choice,transfer
from whole.body_signal import row_hash
from whole.source import prod
from whole.pm_seal import independent_worst

WAVE="twentyfirst"
ROOT=Path("whole/results")/WAVE
CENSUS=Path("results/twentyfirst-census.csv")
BODY=Path(os.environ["BODY_CACHE"])
WORK=Path(sys.argv[1])
STREAM=WORK/"prospective-twentyfirst/graphs-all"
REPLAY=STREAM.parent/"reproduced"
PRODUCT=production_for(WAVE,prod)
ORDERS=("registered","distant",*ARMS)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def distances(blob,g,rows):
    n=int(g["methods"])
    assert digest(blob)==g["sha256"] and 0<n<=len(rows)
    raw=gzip.decompress(blob)
    assert raw.endswith(b"D\t"+g["digest"].encode()+b"\n")
    depth=recover(raw,n)
    assert depth.shape==(2,n) and depth.dtype.kind=="i"
    role=choice.HEADER.index("all_role")
    receiver=choice.HEADER.index("all_deep_receiver")
    seen=0
    check=np.full((2,n),-1,dtype="<i4")
    indices=None
    for line in io.BytesIO(raw):
        if line.startswith(b"R\t"):
            a=line.rstrip(b"\n").split(b"\t")
            r=rows[seen]
            seen+=1
            assert a[1].decode()==r[1]==str(seen) and a[2].decode()==r[2]
            assert a[9].decode()==r[role] and int(r[receiver])==depth[1,seen-1]
        elif line.startswith(b"Z\t"):
            a=line.rstrip(b"\n").split(b"\t")
            if a[1]==b"0":
                indices=[a.index(b"deep_bothcall"),a.index(b"deep_receiver")]
            else:
                check[:,int(a[1])-1]=[int(a[j]) for j in indices]
    assert n==seen and np.array_equal(check,depth)
    assert all(r[3]==str(int(PRODUCT(r[2].rsplit(":",1)[0]))) for r in rows)
    return depth,digest(raw)


def rank(rows,terms,weights,files,record,depth):
    assert all(len(r)==len(choice.HEADER) and not r[0] for r in rows)
    # Exact registered subexpression in predict19 -> intake18_predict ->
    # seventeenth_predict -> sixteenth_predict. Later model variants never feed it.
    bases=transfer.predict(rows,terms,weights)
    registered=score(rows,bases,files,expanded(record))[0]["registered"]
    scores={"registered":registered,**apply(rows,registered,depth)}
    extra,typed,credit,pairs,invalid=combine(rows,files,record["logs"],choice.worst(registered),depth)
    scores.update(extra)
    stats=(int(typed.sum()),int((credit>0).sum()),int(pairs.sum()),invalid,digest(credit.astype("<i8").tobytes()))
    assert tuple(scores)==ORDERS and all(np.isfinite(v).all() for v in scores.values())
    ranks={k:choice.worst(v).astype("<i8") for k,v in scores.items()}
    for k,v in scores.items():
        assert np.array_equal(ranks[k],independent_worst(v))
    priority=np.zeros(len(rows),dtype=bool)
    ix=choice.HEADER.index("all_role")
    priority[:depth.shape[1]]=[r[3]=="1" and r[ix]=="0" and (d==-1 or d>=3)
                               for r,d in zip(rows,depth[0])]
    assert np.array_equal(scores["distant"],priority.astype(np.int64)*len(rows)-ranks["registered"])
    return scores,ranks,int(priority.sum()),stats


def guard(pins):
    allowed={CENSUS,ROOT/"methods.tsv.xz",ROOT/"graphs.csv",BODY/(WAVE+"-observed.gz"),BODY/WAVE/"source.csv"}
    allowed.update(ROOT.parent/f/"future/weights.csv" for f in ("body","any-edit"))
    commands=set()
    for k,p in pins.items():
        allowed.update((BODY/WAVE/(k+".npz"),STREAM/(k+".all.tsv.gz")))
        git=("git","-C",str(WORK/WAVE/(p["repo"]+".git")))
        commands.update({git+("rev-parse",p["parent"]+"^{tree}"),git+("ls-tree","-rz","--full-tree",p["tree"]),
                         git+("cat-file","--batch")})
    allowed={p.resolve() for p in allowed}
    opened=set()
    active=True
    def audit(event,args):
        if not active:
            return
        if event=="open" and isinstance(args[0],(str,bytes)):
            p=Path(os.fsdecode(args[0])).resolve()
            if p in allowed:
                opened.add(p)
            elif p.parent==REPLAY.resolve() and p.suffix==".npz" and args[1]=="w":
                return
            elif p.suffix not in {".py",".pyc",".so"} and p not in (Path(os.devnull),Path(f"/proc/{os.getpid()}/maps")):
                raise RuntimeError(f"Unregistered data input {p}")
        if event=="subprocess.Popen" and tuple(map(os.fsdecode,args[1])) not in commands:
            raise RuntimeError("Unexpected subprocess")
    sys.addaudithook(audit)
    def finish():
        nonlocal active
        active=False
        assert opened==allowed,allowed-opened
        print("checked inputs",len(opened))
    return finish


def csv_bytes(rows):
    f=io.StringIO()
    w=csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return f.getvalue().encode()


def collect(repeat):
    from atlas.sources21 import sources
    assert __debug__ and os.environ["ATLAS_INTAKE"]==WAVE and os.environ["PYTHONHASHSEED"]=="0"
    assert os.environ["GIT_NO_LAZY_FETCH"]==os.environ["GIT_NO_REPLACE_OBJECTS"]=="1"
    assert not any((ROOT/p).exists() for p in ("targets.tsv.gz","all-audit.csv","prior-audit.csv","evaluation","masks.csv","eligibility.csv"))
    assert not {"atlas.ninth","atlas.fresh","atlas.remote"}&sys.modules.keys()
    if repeat:
        REPLAY.mkdir(exist_ok=True)
    finish=guard(transfer.indexed(CENSUS))
    pins=transfer.indexed(CENSUS)
    observed=json.loads(gzip.decompress((BODY/(WAVE+"-observed.gz")).read_bytes()))
    stats=transfer.indexed(BODY/WAVE/"source.csv")
    streams=choice.read(ROOT/"graphs.csv")
    graphs={g["issue"]:g for g in streams if g["view"]=="all"}
    assert len(pins)>0 and len(streams)==2*len(pins) and pins.keys()==observed.keys()==stats.keys()==graphs.keys()
    weights=transfer.models("future")
    receipts=[]
    with threadpool_limits(limits=1),lzma.open(ROOT/"methods.tsv.xz","rt") as f:
        reader=csv.reader(f,delimiter="\t")
        assert next(reader)==choice.HEADER
        for key,part in groupby(reader,lambda r:r[0]):
            rows=list(part)
            order=row_hash(rows)
            pin=pins[key]
            record=observed.pop(key)
            g=graphs[key]
            assert all(g[c]==pin[c] for c in ("parent","repo","tree")) and g["manifest"]==pin["java_manifest_sha256"]
            depth,rawhash=distances((STREAM/(key+".all.tsv.gz")).read_bytes(),g,rows)
            ref=dict(issue=key,parent=pin["parent"],manifest=g["manifest"])
            terms=transfer.body_rank.signal(BODY/WAVE,ref,rows,stats[key])
            files=sources(pin)
            for r in rows:
                r[0]=""
            scores,ranks,count,support=rank(rows,terms,weights,files,record,depth)
            del files,terms
            for r in rows:
                r[0]=key
            assert row_hash(rows)==order
            for receipt in transfer.receipt(key,rows,scores):
                name=receipt["model"]
                assert receipt["candidate_order"]==order
                receipts.append(dict(**receipt,methods=depth.shape[1],priority=count,stream=rawhash,
                    typed=support[0],writers=support[1],witnesses=support[2],invalid=support[3],support=support[4],
                    distances=digest(depth.tobytes()),worst=digest(ranks[name].tobytes())))
            if repeat:
                with (REPLAY/(key+".npz")).open("wb") as out:
                    np.savez_compressed(out,depth=depth,**ranks)
            print("verified",key,len(rows),flush=True)
            del rows,depth,scores,ranks
    finish()
    assert not observed and len(receipts)==len(pins)*len(ORDERS)
    assert {(r["issue"],r["model"]) for r in receipts}=={(k,o) for k in pins for o in ORDERS}
    raw=csv_bytes(receipts)
    path=ROOT/"receipts.csv"
    if not repeat and not path.exists():
        with path.open("xb") as f:
            f.write(raw)
    assert path.read_bytes()==raw
    print("verified",len(receipts),digest(raw))


if __name__=="__main__":
    assert sys.argv[2] in ("seal","repeat")
    collect(sys.argv[2]=="repeat")
