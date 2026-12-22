"""Blind full-list scoring. Keys are used for I/O and receipts only."""
import csv
import gzip
import json
import lzma
import os
import sys
from itertools import groupby
from pathlib import Path
import numpy as np
from threadpoolctl import threadpool_limits

from atlas import predict19 as previous
from atlas import nineteenth_policy as policy
from atlas.ninth_graph import cache, by_key, prod, production_for, sources, wave, dest
from whole.parser19 import parser
from whole.mass19 import SCRATCH, ROOT, digest, read, save, row_hash

MODELS=previous.MODELS+("mass_exact","mass_wide","mass_call","mass_data","mass_agreement")
BODY=Path(os.environ["BODY_CACHE"])
CENSUS=Path("results/nineteenth-census.csv")
REPLAY=dest/"reproduced"


def guard(pins):
    allowed={CENSUS,ROOT/"methods.tsv.xz",ROOT/"pathmass.csv",BODY/(wave+"-observed.gz"),BODY/wave/"source.csv"}
    allowed.update(ROOT.parent/f/"future/weights.csv" for f in ("body","any-edit"))
    commands=set()
    for k,p in pins.items():
        allowed.update((BODY/wave/(k+".npz"), SCRATCH/(k+".json.gz")))
        git=("git","-C",str(cache/(p["repo"]+".git")))
        commands.update({git+("rev-parse",p["parent"]+"^{tree}"),git+("ls-tree","-rz","--full-tree",p["tree"]),
                         git+("cat-file","--batch")})
    cp=os.pathsep.join([os.environ["DIAGNOSTIC_CLASSES"],os.environ["WHOLE_CLASSES"]])
    compiler=("java","-Xmx"+os.environ.get("DIAGNOSTIC_HEAP","6500m"),
              "-Xss4m","-XX:ActiveProcessorCount=3","-XX:+UseParallelGC","-cp",cp,"DiagnosticRules")
    commands.add(compiler)
    allowed={p.resolve() for p in allowed}
    opened,calls=set(),[]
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
            elif p.suffix in {".csv",".gz",".xz",".npz",".tsv",".json",".db",".zip",".zst",".sha256"}:
                raise RuntimeError(f"Unregistered data input {p}")
        if event=="subprocess.Popen":
            command=tuple(map(os.fsdecode,args[1]))
            if command not in commands:
                raise RuntimeError("Unexpected subprocess")
            calls.append(command)
    sys.addaudithook(audit)
    def finish(n):
        nonlocal active
        active=False
        assert opened==allowed and calls.count(compiler)==n,(allowed-opened,calls.count(compiler),n)
        print("checked inputs",len(opened),"compiler passes",n)
    return finish


def credits(blob,checks):
    records=json.loads(gzip.decompress(blob))
    assert tuple(records)==policy.CHANNELS and len(checks)==3
    amounts={}
    for ch,ref in zip(policy.CHANNELS,checks,strict=True):
        assert ref["channel"]==ch and ref["credits"]==digest(blob)
        values={int(i):x for i,x in records[ch].items()}
        assert len(values)==len(records[ch])==int(ref["nonzero"]) and sum(values.values())==int(ref["units"])
        amounts[ch]=values
    return amounts


def rank(rows,terms,weights,files,record,mass,production):
    assert all(not r[0] for r in rows)
    scores,channels,info,marks,recovered=previous.apply(rows,terms,weights,files,record,production)
    scores.update(policy.apply(rows,scores["registered"],mass))
    assert tuple(scores)==MODELS and policy.PRIMARY_MODEL=="mass_agreement"
    assert all(v.shape==(len(rows),) and np.isfinite(v).all() for v in scores.values())
    return scores,channels,info,marks,recovered


def collect(repeat):
    assert wave=="nineteenth" and not any((ROOT/p).exists() for p in
           ("targets.tsv.gz","all-audit.csv","prior-audit.csv","evaluation"))
    previous.check_lock()
    if repeat:
        REPLAY.mkdir(exist_ok=True)
    finish=guard(by_key(wave+"-census"))
    pins=previous.transfer.indexed(CENSUS)
    observed=json.loads(gzip.decompress((BODY/(wave+"-observed.gz")).read_bytes()))
    stats=previous.transfer.indexed(BODY/wave/"source.csv")
    checks={k:list(g) for k,g in groupby(read(ROOT/"pathmass.csv"),lambda r:r["issue"])}
    assert len(pins)==70 and pins.keys()==observed.keys()==stats.keys()==checks.keys()
    weights=previous.transfer.models("future")
    data={name:[] for name in previous.OUTPUTS}
    ranks=[]
    with threadpool_limits(limits=1),lzma.open(ROOT/"methods.tsv.xz","rt") as f:
        reader=csv.reader(f,delimiter="\t")
        assert next(reader)==previous.choice.HEADER
        for key,part in groupby(reader,lambda r:r[0]):
            rows=list(part)
            order=row_hash(rows)
            pin=pins[key]
            record=observed.pop(key)
            ref=dict(issue=key,parent=pin["parent"],manifest=pin["java_manifest_sha256"])
            assert all(x["order"]==order and len(rows)==int(x["pool"]) for x in checks[key])
            mass=credits((SCRATCH/(key+".json.gz")).read_bytes(),checks[key])
            terms=previous.transfer.body_rank.signal(BODY/wave,ref,rows,stats[key])
            files=sources(pin) if any(previous.expanded(record)) or any(previous.rules.screen(record)) else {}
            for r in rows:
                r[0]=""
            with parser(checks[key][0]["parser"]):
                scores,channels,info,marks,recovered=rank(rows,terms,weights,files,record,mass,production_for(wave,prod))
            del files
            for r in rows:
                r[0]=key
            assert row_hash(rows)==order
            data["predictions"].extend(previous.transfer.receipt(key,rows,scores))
            data["channels"].append(dict(issue=key,**channels))
            data["compiler"].append(dict(issue=key,**info))
            data["marks"].extend(dict(issue=key,**m) for m in marks)
            data["recovered"].extend(dict(issue=key,**m) for m in recovered)
            for name,v in scores.items():
                worst=previous.choice.worst(v).astype("<i8")
                assert np.all((worst>0)&(worst<=len(rows)))
                ranks.append(dict(issue=key,model=name,ranks=digest(worst.tobytes()),
                                  top10=" ".join(rows[i][1] for i in np.flatnonzero(worst<=10))))
            if repeat:
                with (REPLAY/(key+".npz")).open("wb") as out:
                    np.savez_compressed(out,**scores)
            print("replay" if repeat else "seal",key,len(rows),flush=True)
            del rows,scores
    finish(sum(r["trigger"] for r in data["compiler"]))
    assert not observed and len(data["predictions"])==len(ranks)==980
    previous.receipt_files(data,create=not repeat)
    if not repeat and not (ROOT/"ranks.csv").exists():
        save(ROOT/"ranks.csv",ranks)
    assert read(ROOT/"ranks.csv")==ranks
    print("verified",len(ranks),"vectors")


if __name__=="__main__":
    assert __debug__ and sys.argv[2:] in (["seal"],["replay"])
    collect(sys.argv[2]=="replay")
