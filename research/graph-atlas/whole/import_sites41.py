"""Reproduce the exact 14 missing member reads on intake 20, independently of intake 21."""
from collections import Counter
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from whole.access_origins import engine,validate_slots

R=Path(os.environ["R"])
BASE=R/"whole/results"
OUT=BASE/"slots40-member"
PRIVATE=Path(os.environ["SITES41"])
CLASSES=Path(os.environ["WHOLE_CLASSES"])

# Disclose only exact imports and coordinates to the private comparison, never source text.
CAPTURE=r'''
                if (bucket.equals("absent") && firstName(t.getExpression()).endsWith("importWithoutSource")) {
                    var unit=getCurrentPath().getCompilationUnit();
                    ExpressionTree x=t.getExpression();
                    while (x instanceof MemberSelectTree m) x=m.getExpression();
                    String suffix="."+((IdentifierTree)x).getName();
                    for (var imp:unit.getImports()) {
                        String exact=imp.getQualifiedIdentifier().toString();
                        if (!imp.isStatic() && exact.endsWith(suffix))
                            g.outStream.println("IMPORT41\t"+slot.method+"\t"+op+"\t"+unit.getSourceFile().getName()+
                                "\t"+g.line(unit,t)+"\t"+g.position(unit,t)+"\t"+g.line(unit,imp)+"\t"+exact);
                    }
                }
'''


def read(p):
    with p.open() as f:
        return list(csv.DictReader(f))


def build():
    assert not CLASSES.exists()
    shutil.copytree(Path(os.environ["LEXICAL_BASE"]),CLASSES)
    src=CLASSES/"MissingAccess.java"
    hook="SlotLexical.collect(this);"
    body=src.read_text()
    assert body.count(hook)==1
    src.write_text(body.replace(hook,hook+"\n        MemberScope.collect(this);"))
    member=CLASSES/"MemberScope.java"
    text=(R/"whole/MemberScope.java").read_text()
    hook='counters.merge(op+"_"+bucket+"_"+status,1,Integer::sum);'
    assert text.count(hook)==1
    member.write_text(text.replace(hook,hook+CAPTURE))
    subprocess.run(["java","-Xmx512m","-XX:ActiveProcessorCount=2","-m","jdk.compiler/com.sun.tools.javac.Main",
                    "-proc:none","-implicit:none","-d",CLASSES,"-cp",CLASSES,src,member],check=True)


def capture(graph,expected):
    key=graph["issue"]
    pin=engine.by_key("twentieth-census")[key]
    assert pin["parent"]==graph["parent"] and pin["java_manifest_sha256"]==graph["manifest"]
    seeds=engine.observations(key,"all")
    assert sha256(json.dumps(seeds,sort_keys=True).encode()).hexdigest()==graph["roots_sha256"]
    positions=[]
    counts={}
    def observer(line):
        if line.startswith(b"SLOT40COUNT\t"):
            _,field,n=line.decode().strip().split("\t")
            assert field not in counts
            counts[field]=int(n)
        if line.startswith(b"IMPORT41\t"):
            _,mid,op,path,no,start,ino,exact=line.decode().strip().split("\t")
            if (mid,op) in expected:
                positions.append((mid,op,path,int(no),int(start),int(ino),exact))
    worker=engine.Worker(heap=2600,cpus=3,extra=True,log_info=True)
    files=engine.sources(pin)
    try:
        stats=worker.run(files,seeds,engine.production_for(engine.wave,engine.prod),observer)
    finally:
        worker.close()
    validate_slots(stats)
    assert graph["digest"]==stats["digest"]
    assert {r["counter"]:int(r["n"]) for r in read(OUT/(key+".csv"))}==counts
    assert Counter((m,op) for m,op,*_ in positions)==expected and len(set(positions))==len(positions)
    records=[]
    for mid,op,path,no,start,ino,exact in sorted(positions):
        assert op=="read" and no>ino>0 and start>=0 and path in files
        records.append(dict(issue=key,id=mid,repo=pin["repo"],parent=pin["parent"],path=path,line=no,start=start,
                            import_line=ino,qualified=exact,file_sha256=sha256(files[path]).hexdigest()))
    payload=json.dumps(records,sort_keys=True).encode()
    file=PRIVATE/(key+".json")
    if not file.exists():
        with file.open("xb") as f:f.write(payload)
    assert file.read_bytes()==payload
    print(key,len(records),sha256(payload).hexdigest(),flush=True)


def main():
    assert __debug__ and engine.wave=="twentieth" and not os.getenv("WHOLE_PLACEBO")
    if sys.argv[1:]==["build"]:
        build()
        return
    assert sys.argv[1:]==["collect"]
    PRIVATE.mkdir(exist_ok=True,parents=True)
    expected=read(OUT/"first.csv")
    assert sum(int(r["n"]) for r in expected)==14 and {r["status"] for r in expected}=={"importWithoutSource"}
    graphs={g["issue"]:g for g in read(BASE/"twentieth/graphs.csv") if g["view"]=="all"}
    keys=sorted({r["issue"] for r in expected})
    assert len(keys)==6
    for key in keys:
        capture(graphs[key],Counter({(r["id"],r["op"]):int(r["n"]) for r in expected if r["issue"]==key}))


if __name__=="__main__":
    main()
