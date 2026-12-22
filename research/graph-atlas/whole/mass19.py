"""PathMass on the unmodified all view with per-stream, per-channel, and order checks."""
import csv
import gzip
import hashlib
import json
import lzma
import os
from collections import Counter
from itertools import groupby
from pathlib import Path
from atlas.ninth_graph import (Worker, observations, sources, production_for, prod,
                               wave, dest, by_key)
from atlas.nineteenth_policy import CHANNELS
from whole.choice import HEADER
from whole.parser19 import parser, statuses
from whole.body_signal import row_hash

ROOT=Path("whole/results/nineteenth")
SCRATCH=dest/"credits"


def digest(x):
    return hashlib.sha256(x).hexdigest()


class HashWriter:
    def __init__(self):
        self.hash=hashlib.sha256()

    def write(self,x):
        self.hash.update(x)
        return len(x)


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def save(path,rows):
    temp=path.with_suffix(".writing")
    with temp.open("w") as f:
        out=csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
        out.writeheader()
        out.writerows(rows)
    temp.replace(path)


def scan(worker,k,rows,g,pin,content):
    assert [pin[c] for c in ("parent","tree","java_manifest_sha256")]==[g[c] for c in ("parent","tree","manifest")]
    roots=observations(k,"all")
    assert digest(json.dumps(roots,sort_keys=True).encode())==g["roots_sha256"]
    files=sources(pin)
    h=hashlib.sha256()
    for path,b in sorted(files.items()):
        h.update(path.encode()+b"\0"+hashlib.sha256(b).digest())
    assert h.hexdigest()==content and len(files)==int(g["parsed"])
    prod_check=production_for(wave,prod)
    n=int(g["methods"])
    assert [r[1] for r in rows[:n]]==list(map(str,range(1,n+1)))
    assert all(r[1].startswith("u") for r in rows[n:])
    assert all(int(r[3])==int(prod_check(r[2].rsplit(":",1)[0])) for r in rows)
    checks={}
    masses={ch:{} for ch in CHANNELS}
    dims=Counter()
    out=HashWriter()
    raw=hashlib.sha256()
    with gzip.GzipFile(filename="",fileobj=out,mode="wb",mtime=0,compresslevel=2) as gz:
        def collect(x):
            if x.startswith(b"Q\t"):
                _,ch,seeds,reach,owners,steps,residual,saved,stopped=x.decode().strip().split("\t")
                assert ch not in checks and ch in CHANNELS
                seeds,reach,owners,steps=map(int,(seeds,reach,owners,steps))
                residual,saved,stopped=map(float,(residual,saved,stopped))
                assert 0<=owners<=reach and 0<=seeds<=reach and 0<=residual<=1e-10
                assert saved>=0 and stopped>=0 and abs(residual+saved+stopped-int(seeds>0))<=1e-8
                checks[ch]=dict(channel=ch,seeds=seeds,reached=reach,owners=owners,steps=steps,
                                residual=residual,saved=saved,stopped=stopped)
                return
            if x.startswith(b"J\t"):
                _,ch,i,q=x.decode().split("\t")
                i,q=int(i),int(q)
                assert ch in checks and 1<=i<=n and 0<q<=10**10 and i not in masses[ch]
                masses[ch][i]=q
                return
            if x.startswith(b"R\t"):
                p=x.decode().rstrip("\n").split("\t")
                i=int(p[1])
                assert p[2]==rows[i-1][2] and p[9]==rows[i-1][15]
                dims["active"]+=int(bool(int(p[9])))
            if x.startswith(b"P\t"):
                _,mode,point,parent,_=x.split(b"\t",4)
                if parent==b"0":
                    dims[int(mode)]+=1
            raw.update(x)
            gz.write(x)
        stats=worker.run(files,roots,prod_check,collect)
    del files
    assert tuple(checks)==CHANNELS
    for field,v in stats.items():
        assert str(v)==(g.get(field) or "0"),(k,field,v,g.get(field))
    assert out.hash.hexdigest()==g["sha256"]
    with gzip.open(dest/"graphs-all"/(k+".all.tsv.gz")) as original:
        assert hashlib.file_digest(original,"sha256").digest()==raw.digest()
    assert checks["wide"]["reached"]==int(g["extra_deep_receiver_nodes"] or 0)
    assert checks["call"]["reached"]==int(g["extra_deep_bothcall_nodes"] or 0)
    assert checks["exact"]["reached"]>=int(g["visited_exact"] or 0)
    assert [checks[c]["seeds"] for c in CHANNELS]==[dims[4],dims[1],dims[7]]
    assert dims["active"]==dims[7]
    summary=[]
    for ch,r in checks.items():
        units=sum(masses[ch].values())
        zero=r["owners"]-len(masses[ch])
        assert zero>=0 and units*1e-10<=r["saved"]+n*5e-11+1e-8
        summary.append(dict(issue=k,**r,nonzero=len(masses[ch]),zero=zero,units=units))
    return raw.hexdigest(),summary,masses


def run():
    assert wave=="nineteenth" and not any(os.getenv(v) for v in ("JAVA_TOOL_OPTIONS","WHOLE_PLACEBO","MASS_DUMP"))
    assert not (ROOT/"targets.tsv.gz").exists()
    SCRATCH.mkdir(exist_ok=True)
    graphs={r["issue"]:r for r in read(ROOT/"graphs.csv") if r["view"]=="all"}
    src={r["issue"]:r for r in read(ROOT/"source-content.csv")}
    pins=by_key(wave+"-census")
    assert len(pins)==70 and pins.keys()==src.keys()==graphs.keys()
    tags=statuses()
    active=worker=None
    reports=[]
    try:
        with lzma.open(ROOT/"methods.tsv.xz","rt") as f:
            reader=csv.reader(f,delimiter="\t")
            assert next(reader)==HEADER
            for k,part in groupby(reader,lambda r:r[0]):
                rows=list(part)
                g=graphs.pop(k)
                key=dict(issue=k,graph=g["digest"],compressed=g["sha256"],roots=g["roots_sha256"],
                         order=row_hash(rows),declarations=g["methods"],pool=len(rows))
                receipt=SCRATCH/(k+".json")
                path=SCRATCH/(k+".json.gz")
                if not receipt.exists():
                    if tags[k]!=active:
                        if worker is not None:
                            worker.close()
                        active=tags[k]
                        worker=Worker(heap=5400,cpus=3,extra=True,log_info=True)
                    with parser(active):
                        stream,summary,values=scan(worker,k,rows,g,pins[k],src[k]["path_content_sha256"])
                    blob=gzip.compress(json.dumps(values,separators=(",",":")).encode(),mtime=0)
                    path.write_bytes(blob)
                    tmp=receipt.with_suffix(".writing")
                    tmp.write_text(json.dumps([dict(**key,parser=active,stream=stream,credits=digest(blob),**{c:v for c,v in r.items() if c!="issue"}) for r in summary]))
                    tmp.replace(receipt)
                meta=json.loads(receipt.read_bytes())
                assert [r["channel"] for r in meta]==list(CHANNELS)
                assert all(key.items()<=r.items() and digest(path.read_bytes())==r["credits"] for r in meta)
                reports.extend(meta)
                print("mass",k,len(rows),flush=True)
                del rows
    finally:
        if worker is not None:
            worker.close()
    assert not graphs and len(reports)==210
    save(ROOT/"pathmass.csv",reports)


if __name__=="__main__":
    assert __debug__
    run()
