"""Reconcile stock failures with exact parent paths, patch invocations and retry output."""
import csv
import hashlib
import json
import re
import subprocess as sp
import sys
from pathlib import Path
from atlas.ninth_graph import by_key,cache,dest
from whole.parser19 import FIX,ENUM
from whole.mass19 import read,save,ROOT


def classify(log):
    tag=None
    seen={}
    for line in log.read_text().splitlines():
        if line.startswith("start "):
            _,key,mode,compiler=line.split()
            tag=key,mode
            assert tag not in seen
            seen[tag]=[compiler,[]]
        if line.startswith("NONENUM_RETRY "):
            _,path,pos=line.split()
            assert seen[tag][0]==ENUM
            seen[tag][1].append((path,int(pos)))
    return seen


def check(log,views):
    data=by_key("nineteenth-census")
    scanner=read(dest/"parser-recovery.csv")
    cases=read(dest/"parser.csv")
    runs=classify(log)
    results=[]
    for r in cases:
        key=r["issue"]
        p=data[key]
        git=["git","-C",cache/(p["repo"]+".git")]
        template=[x for x in scanner if x["issue"]==key]
        assert len(template)==int(r["scanner_files"])
        assert (r["parser"]==FIX)==bool(template)
        assert int(r["stock_failure"])==int(r["parser"]!="stock")
        for t in template:
            assert "/codegen/templates/" in t["path"]
            assert sp.check_output(git+["rev-parse",p["tree"]+":"+t["path"]]).decode().strip()==t["blob"]
        for view in views:
            parser,positions=runs[key,view]
            assert parser==r["parser"] and bool(positions)==(parser==ENUM)
            if view=="all":
                assert runs[key,"prior"]==runs[key,view]
            info=dest/("graphs-"+view)/(key+".all.json")
            meta=json.loads(info.read_bytes())
            assert meta["tree"]==p["tree"] and meta["parsed"]==int(r["files"])
            for path,pos in positions:
                oid=sp.check_output(git+["rev-parse",p["tree"]+":"+path]).decode().strip()
                raw=sp.check_output(git+["cat-file","blob",oid])
                assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==oid
                s=raw.decode("utf8","replace").encode("utf-16-le")
                nearby=s[max(0,2*(pos-80)):2*(pos+80)].decode("utf-16-le")
                assert re.search(r"\bEnumeration\s+enum\s*=",nearby)
                results.append(dict(issue=key,view=view,path=path,blob=oid,position=pos,compiler=parser))
    assert len(results)==3*len(views) and len({r["blob"] for r in scanner})==17
    save(ROOT/("member-"+views[-1]+".csv"),results)
    print("verified",len(cases),len(scanner),len(results))


if __name__=="__main__":
    assert __debug__ and sys.argv[3] in ("prior","all")
    check(Path(sys.argv[2]),["prior"] if sys.argv[3]=="prior" else ["prior","all"])
