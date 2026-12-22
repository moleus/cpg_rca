"""Explain changes using the exact frozen writer weights. Never export property names."""
from collections import defaultdict, Counter
from hashlib import sha256
import lzma
from pathlib import Path
import os
import numpy as np
from atlas.state_links import BREAK,ends
from whole.fit_audit import ROOT,indexed,table,save
from whole.pm_seal import ARMS as MASS,batches
from whole.pm_evaluate import ranks
from whole.order20 import OUT as ORDERS,records
from whole.state_audit40 import OUT,WAVES,RECENT,hit

wave=os.environ.get("ATLAS_INTAKE")
TYPES=("access","key","file")
PAIRS=(("soft","writers"),("soft","qualified"),("qualified","state"),("shifted","state"),("writers","state"))


def originals(selected):
    if wave==RECENT:
        with lzma.open(ORDERS,"rb") as f:
            for a,b in records():
                n=int(a["pool"])
                k=a["issue"]
                assert len(f.read(9*n))==9*n
                raw=f.read(4*n)
                assert len(f.read(4*n))==4*n
                if k in selected:
                    yield k,(int(a["methods"]),np.frombuffer(raw,"<i4"))
            assert not f.read(1)
    else:
        inv=indexed(table(ROOT/"pm-transfer/inventory.csv"))
        with (ROOT/"pm-transfer/ranks.xz").open("rb") as f:
            for k in selected:
                r=inv[k]
                assert r["wave"]==wave
                f.seek(int(r["registered_offset"]))
                yield k,(int(r["methods"]),ranks(f,r,"registered")[MASS.index("base")].copy().astype("<i4"))


def explain(rows,files,direct,base,ref):
    n=len(rows)
    assert n==len(base)==int(ref["pool"])
    assert sha256(base.tobytes()).hexdigest()==ref["registered"]
    assert sha256("".join("\t".join(r[:3])+"\n" for r in rows).encode()).hexdigest()==ref["order"]
    groups=defaultdict(list)
    for i,r in enumerate(rows[:direct]):
        path,span=r[2].rsplit(":",1)
        lo,hi=map(int,span.split(" ",1)[0].split("-"))
        groups[path].append((i,lo,hi))
    links=defaultdict(lambda:[[],[]])
    eligible=np.array([i<direct and r[3]=="1" and r[15]=="0" for i,r in enumerate(rows)])
    invalid=0
    for owner,(path,spans) in enumerate(groups.items()):
        lines=BREAK.split(files[path])
        for i,lo,hi in spans:
            if not 0<lo<=hi<=len(lines):
                invalid+=1
                continue
            get,put=ends(b"\n".join(lines[lo-1:hi]),owner)
            root=rows[i][15]!="0"
            mass=1. if root else (6./(5+int(base[i])))**2
            for key in get:
                links[key][0].append((i,mass/len(get),root))
            if eligible[i]:
                for key in put:
                    links[key][1].append(i)
    assert invalid==int(ref["invalid"])
    credit=np.zeros(n)
    pairs=np.zeros(n,dtype=np.int64)
    details=defaultdict(Counter)
    for key,(reads,writes) in links.items():
        if not reads or not writes:
            continue
        category=key[0] if isinstance(key[0],str) else "file"
        assert category in TYPES
        total=sum(v for _,v,_ in reads)
        rooted=sum(v for _,v,root in reads if root)
        nroot=sum(root for _,_,root in reads)
        own={i:v for i,v,_ in reads}
        for i in writes:
            others=len(reads)-int(i in own)
            if not others:
                continue
            den=others*len(writes)
            value=(total-own.get(i,0.))/den
            credit[i]+=value
            pairs[i]+=others
            c=details[i]
            c[category]+=value
            c["root"]+=rooted/den
            c["roots"]+=nroot
            c["keys"]+=1
            c["peers"]+=others
    fixed=np.rint(credit*1e10).astype("<i8")
    assert sha256(fixed.tobytes()).hexdigest()==ref["support"]
    assert int(pairs.sum())==int(ref["witnesses"]) and int((fixed>0).sum())==int(ref["writer_count"])
    return details,fixed,np.roll(fixed,n//2)*eligible


def run():
    assert __debug__ and wave in [*WAVES,RECENT]
    from atlas.ninth_graph import sources
    paired=indexed(table(OUT/(wave+"-paired.csv")))
    selected={k for k,r in paired.items() if any(hit(r,a,n)!=hit(r,b,n) for a,b in PAIRS for n in (1,3,10))}
    if not selected:
        print(wave,"no changed component decisions")
        return
    original=dict(originals(selected))
    pins=indexed(table(Path("results")/(wave+"-census.csv")))
    refs=indexed(table(OUT/(wave+"-receipts.csv")))
    edits=defaultdict(list)
    for r in table(OUT/(wave+"-edits.csv")):
        edits[r["issue"]].append(r)
    result=[]
    for k,rows in batches(wave,selected):
        direct,base=original.pop(k)
        assert refs[k]["manifest"]==pins[k]["java_manifest_sha256"]
        details,credit,rotated=explain(rows,sources(pins[k]),direct,base,refs[k])
        for r in edits[k]:
            i=int(r["id"])-1
            c=details[i]
            assert credit[i]==int(r["credit"]) and c["peers"]==int(r["witnesses"])
            result.append(dict(issue=k,id=i+1,credit=credit[i],maximum=int(credit.max()),
                               shifted=rotated[i],typed=r["typed"],keys=c["keys"],pairs=c["peers"],
                               root_pairs=c["roots"],**{a:round(c[a]*1e10) for a in (*TYPES,"root")}))
        del details,credit,rotated
    assert not original and {r["issue"] for r in result}==selected
    save(OUT/(wave+"-components.csv"),result)
    print(wave,len(selected),"cases",len(result),"edits",flush=True)


if __name__=="__main__":
    run()
