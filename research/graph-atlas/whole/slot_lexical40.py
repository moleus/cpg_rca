"""Optional shadow pass on complete snapshots with gaps intersecting direct edits."""
import csv
from collections import Counter,defaultdict
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from whole.access_origins import engine,validate_slots

R=Path(os.environ["R"])/"whole/results"
ORIGINAL=R/"slots40"
OUT=R/"slots40-lexical"
CLASSES=Path(os.environ["WHOLE_CLASSES"])
CATEGORIES=("All","Read","Write","Formal")


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def counters(path):
    return {r["counter"]:int(r["n"]) for r in read(path)}


def eligible(k):
    d=counters(ORIGINAL/(k+".csv"))
    return d["slotEdits"]>0 or d["slotParameterEdits"]>0


def build():
    # Keep the original .class files and measured graph implementation unchanged.
    assert not CLASSES.exists()
    shutil.copytree(Path(os.environ["SLOT_BASE"]),CLASSES)
    src=Path("whole/MissingAccess.java").read_text()
    scan="for (var unit:units) audit.scan(unit,null);"
    point="parameters.clear();\n        audit.normalize();\n        "+scan
    assert src.count(point)==1
    helper=CLASSES/"MissingAccess.java"
    helper.write_text(src.replace(point,"audit.normalize();\n        "+scan+"\n        SlotLexical.collect(this);\n        parameters.clear();"))
    subprocess.run(["java","-Xmx512m","-XX:ActiveProcessorCount=2","-m","jdk.compiler/com.sun.tools.javac.Main",
                    "-proc:none","-implicit:none","-d",CLASSES,"-cp",CLASSES,helper,Path(__file__).with_name("SlotLexical.java")],check=True)


def controls():
    examples=[
        ("method","int f(int a) { return a+1; }",1),
        ("local","int f() { int a=1; return a+1; }",1),
        ("catch","Object f(){try{return null;}catch(Exception ex){return ex;}}",1),
        ("lambda","java.util.function.IntUnaryOperator f(){return i -> i+1;}",1),
        ("enhanced","int f(){ for(int n:new int[]{1}) {return n;} return 0;}",1),
        ("field","int a; int f(){return a+1;}",0),
        ("late","int a; int f(){int x=a+1; int a=1; return 3;}",0),
        ("sibling","int a; int f(){ {int a=1;} return a+1; }",0),
        ("repeated","void f(){ {int a=1; int q=a+1;} {int a=2; int q=a+2;} }",0),
        ("nested","int f(int n){class B {int f(){return n+1;}} return 0;}",0),
        ("unrelated","void f(){ int x=1; int z=unknown+1; }",0),
        ("assignment","void f(int x){ x++; }",2),
    ]
    runner=engine.Worker(heap=512,cpus=2,extra=True,log_info=True)
    try:
        for name,fragment,known in examples:
            code=("class A { "+fragment+" }").encode()
            r=runner.run({"A.java":code},{},lambda _: True,lambda _:None)
            validate_slots(r)
            assert not r["syntax"]
            measured=sum(v for k,v in r.items() if k.startswith("lexicalCheck_agree_"))
            assert measured==known and r["lexicalCandidates"]==0,(name,known,measured,r["lexicalCandidates"])
            assert not sum(v for k,v in r.items() if k.startswith("lexicalCheck_disagree_"))
        print("verified",len(examples),"lexical controls")
    finally:
        runner.close()


def measure(g):
    k=g["issue"]
    assert eligible(k) and g["view"]=="all"
    pin=engine.by_key("twentieth-census")[k]
    assert pin["parent"]==g["parent"] and pin["java_manifest_sha256"]==g["manifest"]
    seeds=engine.observations(k,"all")
    assert hashlib.sha256(json.dumps(seeds,sort_keys=True).encode()).hexdigest()==g["roots_sha256"]
    owners=defaultdict(set)
    old=defaultdict(set)
    positions=Counter()
    def observe(line):
        if line.startswith(b"SLOT40USE\t"):
            _,mid,op,form,status,parent,candidate=line.decode().strip().split("\t")
            assert 0<int(mid)<=int(g["methods"]) and candidate in ("0","1")
            positions[int(mid),op,form,status,parent,int(candidate)]+=1
        if line.startswith((b"SLOT40OWNER\t",b"U\t")):
            prefix,name,mid=line.decode().strip().split("\t")
            dest=(owners if prefix=="SLOT40OWNER" else old)[name]
            assert 0<int(mid)<=int(g["methods"]) and int(mid) not in dest
            dest.add(int(mid))
    large=g["repo"]=="netbeans"
    if large:
        os.environ["JAVA_TOOL_OPTIONS"]+=" -XX:NewSize=512m -XX:MaxNewSize=512m"
    runner=engine.Worker(heap=9200 if large else 2600,cpus=3,extra=True,log_info=True)
    try:
        stats=runner.run(engine.sources(pin),seeds,engine.production_for(engine.wave,engine.prod),observe)
    finally:
        runner.close()
    validate_slots(stats)
    assert stats["digest"]==g["digest"]
    for field in ("parsed","methods","boundMethods","nodes","edges","diagnostics","syntax","varSyntax",
                  "boundAccess","unboundAccess","varUnbound_read","varUnbound_write","var_parameter_unbound"):
        assert stats.get(field,0)==int(g[field] or 0)
    previous=counters(ORIGINAL/(k+".csv"))
    for name,val in stats.items():
        if name.startswith("slot"):
            assert previous[name]==val,(k,name)
    assert owners["All"]==owners["Read"]|owners["Write"] and owners["All"]<=old["1"]
    assert owners["Formal"]<=owners["All"] & old["3"]
    counts=Counter({a:b for a,b in stats.items() if a.startswith("lexical")})
    assert counts["lexicalCandidates"]==sum(n for a,n in counts.items() if a.startswith("lexicalCandidate_"))
    edits={int(r["id"]):r for r in read(R/"twentieth/evaluation/edits.csv") if r["issue"]==k}
    for group in CATEGORIES:
        targets=[edits[i] for i in owners[group] & edits.keys()]
        counts[group+"Methods"]=len(owners[group])
        counts[group+"Edits"]=len(targets)
        counts[group+"Reached"]=sum(0<int(r["deep_receiver"])<=24 for r in targets)
        counts[group+"Top10"]=sum(0<int(r["registered"])<=10 for r in targets)
    assert {m for m,*_ in positions}==old["1"]
    assert {m for m,*_,flag in positions if flag}==owners["All"]
    assert sum(count for (*_,flag),count in positions.items() if flag)==counts["lexicalCandidates"]
    details=[]
    for (mid,op,form,status,parent,flag),n in sorted(positions.items()):
        if mid in edits:
            details.append(dict(issue=k,id=mid,op=op,form=form,status=status,parent=parent,candidate=flag,n=n))
    OUT.mkdir(exist_ok=True)
    (OUT/"details").mkdir(exist_ok=True)
    dest=OUT/"details"/(k+".csv")
    temp=dest.with_suffix(".writing")
    with temp.open("w") as f:
        writer=csv.DictWriter(f,fieldnames="issue id op form status parent candidate n".split(),lineterminator="\n")
        writer.writeheader()
        writer.writerows(details)
    if dest.exists():
        assert dest.read_bytes()==temp.read_bytes()
    temp.replace(dest)
    path=OUT/(k+".csv")
    temp=path.with_suffix(".writing")
    with temp.open("w") as f:
        writer=csv.writer(f,lineterminator="\n")
        writer.writerow(["issue","digest","counter","n"])
        for name,val in sorted(counts.items()):
            writer.writerow([k,g["digest"],name,val])
    if path.exists():
        assert path.read_bytes()==temp.read_bytes()
    temp.replace(path)
    print(k,counts["lexicalCandidates"],counts["AllEdits"],flush=True)


if __name__=="__main__":
    assert __debug__ and engine.wave=="twentieth" and not os.getenv("WHOLE_PLACEBO")
    if sys.argv[1:]==["build"]:
        build()
        controls()
    elif sys.argv[1:]==["controls"]:
        controls()
    else:
        graphs={r["issue"]:r for r in read(R/"twentieth/graphs.csv") if r["view"]=="all"}
        assert len(graphs)==39
        if sys.argv[1:]==["keys"]:
            for key in sorted(graphs):
                if eligible(key):
                    print(key)
        else:
            assert len(sys.argv)==2
            measure(graphs[sys.argv[1]])
