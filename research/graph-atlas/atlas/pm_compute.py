"""One original all-view snapshot per worker request. No labels or new projects."""
import gzip
import hashlib
import io
import json
import math
import os
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

from .ninth_graph import Worker, observations, prod, production_for, sources, wave, by_key
from .target_paths import LEGACY
from routes_seal import RESULTS, read, sha, batches, LINE, OUT, keyed, WAVES
from path_mass import CHANNELS

ROOT=Path(os.environ["PMROOT"])
SIDE=Path(os.environ["MASS_SIDE"])


def keys(w):
    if w=="eighteenth":
        return {r["issue"] for r in read(RESULTS/w/"predictions.csv")}
    assert w in WAVES
    return {r["issue"] for r in read(LINE/"sources.csv") if r["wave"]==w}


def scan(worker,k,rows,g,pin,content):
    assert g["parent"]==pin["parent"] and g["tree"]==pin["tree"] and g["manifest"]==pin["java_manifest_sha256"]
    roots=observations(k,"all")
    assert sha(json.dumps(roots,sort_keys=True).encode())==g["roots_sha256"]
    files=sources(pin)
    h=hashlib.sha256()
    for path,b in sorted(files.items()):
        h.update(path.encode()+b"\0"+hashlib.sha256(b).digest())
    assert h.hexdigest()==content and len(files)==int(g["parsed"])
    prod_check=production_for(wave,prod)
    n=int(g["methods"])
    assert [r[1] for r in rows[:n]]==list(map(str,range(1,n+1)))
    assert all(r[1].startswith("u") for r in rows[n:])
    order=sha("".join("\t".join(r[:3])+"\n" for r in rows).encode())
    for r in rows[:n]:
        assert int(r[3])==int(prod_check(r[2].rsplit(":",1)[0]))
    out=io.BytesIO()
    raw=hashlib.sha256()
    masses={ch:np.zeros(len(rows),dtype="<i8") for ch in CHANNELS}
    single={ch:np.zeros(len(rows),dtype="<f8") for ch in CHANNELS}
    checks={}
    dims=Counter()
    valid=set()
    with gzip.GzipFile(filename="",fileobj=out,mode="wb",mtime=0,compresslevel=2) as gz:
        def collect(x):
            if x.startswith(b"Q\t"):
                _,ch,seeds,reach,owners,steps,residual,saved,stopped=x.decode().strip().split("\t")
                assert ch not in checks and ch in CHANNELS
                seeds,reach,owners,steps=map(int,(seeds,reach,owners,steps))
                residual,saved,stopped=map(float,(residual,saved,stopped))
                assert 0<=owners<=reach and 0<=seeds<=reach and 0<=residual<=1e-10
                assert abs(residual+saved+stopped-int(seeds>0))<=1e-8
                checks[ch]=dict(channel=ch,seeds=seeds,reached=reach,owners=owners,steps=steps,
                                residual=residual,saved=saved,stopped=stopped)
                return
            if x.startswith(b"J\t"):
                _,ch,i,q=x.decode().split("\t")
                i,q=int(i),int(q)
                assert ch in checks and 1<=i<=n and 0<q<=10**10 and not masses[ch][i-1]
                masses[ch][i-1]=q
                return
            if x.startswith(b"R\t"):
                p=x.decode().rstrip("\n").split("\t")
                i=int(p[1])
                assert p[2]==rows[i-1][2] and p[9]==rows[i-1][15]
                if int(p[9]):
                    valid.add(i)
            if x.startswith(b"P\t"):
                _,mode,point,parent,_=x.split(b"\t",4)
                if parent==b"0":
                    dims[int(mode)]+=1
            raw.update(x)
            gz.write(x)
        stats=worker.run(files,roots,prod_check,collect)
    del files
    assert tuple(checks)==CHANNELS
    for field in ("digest","methods","nodes","edges","methodEdges","parsed","diagnostics","syntax",
                  "boundMethods","boundAccess","frameCalls","exactFrameNodes","logs","visited_receiver","visited_exact"):
        assert str(stats.get(field,0))==(g[field] or "0"),(k,field,stats.get(field),g[field])
    if wave!="eighteenth":
        expected=keyed(OUT/"inventory.csv")[k]
        assert expected["stream"]==raw.hexdigest(),(k,"original stream",raw.hexdigest(),expected["stream"])
    assert sha(out.getvalue())==g["sha256"],(k,"gzip",sha(out.getvalue()),g["sha256"])
    assert checks["wide"]["reached"]==int(g["extra_deep_receiver_nodes"] or 0)
    assert checks["call"]["reached"]==int(g["extra_deep_bothcall_nodes"] or 0)
    assert checks["exact"]["reached"]>=int(g["visited_exact"] or 0)
    assert [checks[c]["seeds"] for c in CHANNELS]==[dims[4],dims[1],dims[7]]
    assert len(valid)==dims[7]
    pairs=[]
    counts={}
    for line in SIDE.read_text().splitlines():
        tag,*p=line.split("\t")
        if tag=="B":
            ch,reach=p
            assert int(reach)<=checks[ch]["reached"]
            checks[ch]["max_reached"]=int(reach)
        elif tag=="V":
            ch,i,q=p
            i,q=int(i),float(q)
            assert 0<i<=n and 0<q<=1 and not single[ch][i-1]
            single[ch][i-1]=q
        elif tag=="W":
            kind,r,w,rl,wl,a,b,op,act=p
            r,w,rl,wl,a,b=map(int,(r,w,rl,wl,a,b))
            assert r in valid and w not in valid and 1<=w<=n and rows[w-1][3]=="1"
            for m,loc in ((r,rl),(w,wl)):
                lo,hi=map(int,rows[m-1][2].rsplit(":",1)[1].split()[0].split("-"))
                assert lo<=loc<=hi
            assert 0<=a<=n and 0<=b<=n and (kind=="same")==bool(a and a==b)
            pairs.append(dict(kind=kind,reader=r,writer=w,read_line=rl,write_line=wl,
                              read_getter=a,write_getter=b,read_action=op,write_action=act))
        elif tag=="C":
            counts[p[0]]=int(p[1])
        else:
            assert tag=="END" and p==[str(n)]
    assert tag=="END"
    assert all(counts.get(c,0)==sum(e["kind"]==c for e in pairs) for c in ("same","different","unknown","external"))
    for ch,r in checks.items():
        v=masses[ch]
        maxv=single[ch]
        r.update(nonzero=int((v>0).sum()),zero=r["owners"]-int((v>0).sum()),credit=sha(v.tobytes()),
                 strongest=sha(maxv.tobytes()),max_owners=int((maxv>0).sum()),units=int(v.sum()))
        assert 0<=r["zero"] and r["nonzero"]<=r["owners"] and r["max_owners"]<=r["owners"]
        assert r["units"]*1e-10<=r["saved"]+n*5e-11+1e-8
    meta=dict(wave=wave,issue=k,graph=g["digest"],manifest=g["manifest"],content=content,roots=g["roots_sha256"],
              stream=raw.hexdigest(),gzip=g["sha256"],order=order,pool=len(rows),unmatched=len(rows)-n,
              methods=n,files=g["parsed"],nodes=g["nodes"],edges=g["edges"],syntax=g["syntax"] or 0,
              errors=g["diagnostics"] or 0,active=len(valid))
    return meta,checks,counts,pairs,masses,single


def run():
    wanted=keys(wave)
    assert len(wanted)==dict(zip([*WAVES,"eighteenth"],[32,41,44,19,6,75,8,3,10,4]))[wave]
    folder=ROOT/"mass"
    folder.mkdir(exist_ok=True)
    ref={r["issue"]:r for r in read(RESULTS/wave/"graphs.csv") if r["view"]=="all"}
    src=keyed(RESULTS/wave/"source-content.csv" if wave=="eighteenth" else LINE/"sources.csv")
    pins=by_key(wave+"-census")
    assert not os.getenv("JAVA_TOOL_OPTIONS")
    parser=None
    if wave=="fourteenth":
        fix=Path(os.environ["PM_PARSER"])
        compiled=list(fix.rglob("*.class"))
        assert len(compiled)==1 and compiled[0].name=="VirtualParser$VirtualScanner.class"
        fingerprint=sha(compiled[0].read_bytes())
        census=keyed(RESULTS/wave/"parser.csv")
        stock={r["issue"]:r for r in read(RESULTS/wave/"stock.csv") if r["view"]=="all"}
        saved=keyed(OUT/"inventory.csv")
        parser={k:bool(int(census[k]["assertions"])) for k in wanted}
        assert sum(parser.values())==33
        for k,r in parser.items():
            assert stock[k]["parser"]==(fingerprint if r else "stock")
            assert stock[k]["stock_raw_sha256"]==saved[k]["stream"]
    recovery=False
    worker=Worker(heap=5400,cpus=3,extra=True,log_info=wave not in LEGACY)
    try:
        for k,rows in batches(wave,wanted):
            wanted.remove(k)
            node=folder/(k+".npz")
            receipt=node.with_suffix(".json")
            if receipt.exists():
                assert sha(node.read_bytes())==json.loads(receipt.read_bytes())[-1]
                continue
            if parser and parser[k]!=recovery:
                worker.close()
                recovery=parser[k]
                if recovery:
                    os.environ["JAVA_TOOL_OPTIONS"]="--patch-module=jdk.compiler="+str(fix)
                else:
                    os.environ.pop("JAVA_TOOL_OPTIONS",None)
            t=time.monotonic()
            print(wave,k,"start",len(rows),flush=True)
            data=scan(worker,k,rows,ref[k],pins[k],src[k]["path_content_sha256" if wave=="eighteenth" else "content"])
            meta,checks,counts,events,masses,single=data
            np.savez_compressed(node,**masses,**{"max_"+c:v for c,v in single.items()})
            pending=receipt.with_suffix(".writing")
            pending.write_text(json.dumps([meta,checks,counts,events,sha(node.read_bytes())]))
            pending.replace(receipt)
            print(k,"OK",round(time.monotonic()-t,2),len(events),flush=True)
            del data,masses,single
    finally:
        worker.close()
        os.environ.pop("JAVA_TOOL_OPTIONS",None)
    assert not wanted
    print(wave,"COMPLETE",flush=True)


if __name__=="__main__":
    assert __debug__ and len(sys.argv)==2
    run()
