"""Rebuild four published parent graphs, then audit #60 on the resulting distances."""
from collections import defaultdict
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys

from atlas.target_paths import LEGACY, production_for
from whole.worker import Worker
from whole.fit_audit import ROOT, table, indexed
from whole.source import filehash, prod

CASES={"SENTRY-1265":"twentyfirst","SENTRY-1007":"twentyfirst",
       "SUBMARINE-1124":"twentieth","ZEPPELIN-3818":"ninth"}
BASE=ROOT/"anchors60"
LAB=Path(os.environ["LAB"])
SCRATCH=Path(os.environ["RUN"])
DIRS={"ninth":LAB/"ninth/w","twentieth":Path(os.environ["W20"]),"twentyfirst":Path(os.environ["W21"])}
FIELDS={
    "projection":"mode payload",
    "coord":"index line matches method",
    "seed":"node method line op role log frame exact broad",
    "route":"mode target distance flags",
    "edge":"mode target step node method line op decl kind decl_method decl_line edge rel site site_line ordinary bit production",
    "walk":"mode roots visited methods production maximum",
    "depth":"id production role values ordinary line method",
}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def build(home,legacy):
    home.mkdir(parents=True,exist_ok=False)
    sources=[]
    for name in ("VariableGraph","Whole","Coverage","VariableCoverage","Witness65"):
        src=Path("runtime" if name=="VariableGraph" else "whole",name+".java")
        code=src.read_text()
        assert code.count("final class "+name+" extends ")==1
        code=code.replace("final class "+name+" extends ","class "+name+" extends ")
        if name=="Whole":
            assert code.count("new Whole(")==1
            code=code.replace("new Whole(","new Witness65(")
        if legacy and name=="Witness65":
            code=code.replace("extends VariableCoverage","extends Whole")
        dest=home/src.name
        dest.write_text(code)
        sources.append(dest)
    sources.extend(Path("whole",n+".java") for n in ("Alternatives","Extra","LoopLinks","Detail","Placebo"))
    subprocess.run(["java","-Xmx512m","-XX:ActiveProcessorCount=2","-m",
                    "jdk.compiler/com.sun.tools.javac.Main","-proc:none","-cp",home,"-d",home,*sources],check=True)


def inputs(issue,wave,r,view):
    src=Path("atlas/ninth_graph.py").read_text()
    block=src[src.index("def sources("):src.index("def build(worker")]
    dest=DIRS[wave]/("prospective" if wave=="ninth" else "prospective-"+wave)
    ctx=dict(hashlib=hashlib,gzip=gzip,json=json,subprocess=subprocess,filehash=filehash,
             dest=dest,cache=DIRS[wave]/wave)
    exec(compile(block,"atlas/ninth_graph.py","exec"),ctx)
    return ctx["sources"](r),ctx["observations"](issue,view)


def run(home,issue,wave,view,edits):
    r=indexed(table(Path("results",wave+"-census.csv")))[issue]
    g,=[r for r in table(ROOT/wave/"graphs.csv") if r["issue"]==issue and r["view"]==view]
    files,seeds=inputs(issue,wave,r,view)
    assert r["parent"]==g["parent"] and g["tree"]==r["tree"] and g["manifest"]==r["java_manifest_sha256"]
    assert sha(json.dumps(seeds,sort_keys=True).encode())==g["roots_sha256"]
    assert all(int(g[k])==len(v) for k,v in seeds.items())
    os.environ["WHOLE_CLASSES"]=str(home)
    (home/"targets.txt").write_text("".join(str(k)+"\n" for k in sorted(edits)))
    obs=defaultdict(list)
    buf=io.BytesIO()
    worker=Worker(heap=3072,cpus=1,extra=True,log_info=wave not in LEGACY)
    try:
        with gzip.GzipFile(filename="",fileobj=buf,mode="wb",mtime=0,compresslevel=2) as compressed:
            def consume(line):
                if not line.startswith(b"O65\t"):
                    compressed.write(line)
                    return
                _,kind,*xs=line.decode().rstrip("\n").split("\t")
                obs[kind].append(dict(zip(FIELDS[kind].split(),xs,strict=True)))
            stats=worker.run(files,seeds,production_for(wave,prod),consume)
    finally:
        worker.close()
    assert stats["parsed"]==len(files)==int(r["regular_java"])
    bad={k:(g.get(k),v) for k,v in stats.items() if str(v)!=g.get(k)}
    print(issue,view,len(files),stats["methods"],"digest",stats["digest"]==g["digest"],
          "gzip",sha(buf.getvalue())==g["sha256"],"mismatches",list(bad)[:12],flush=True)
    assert not bad,bad
    assert sha(buf.getvalue())==g["sha256"]
    assert len(obs["depth"])==stats["methods"]
    for field,stat in zip(("log","frame","exact","broad"),("logs","frameCalls","extra_rawLines","extra_rawCalls")):
        assert sum(int(x[field]) for x in obs["seed"])==stats[stat]
    assert len(obs["coord"])==stats["extra_observed"]
    assert len(obs["walk"])==48 and len(obs["route"])==48*len(edits)
    obs["graph"]=[{k:g[k] for k in ("parent","tree","manifest","roots_sha256","digest","sha256",
                   "parsed","methods","nodes","edges","syntax","diagnostics","anchors","stack","lines",
                   "extra_observed","extra_unique","extra_absent","extra_ambiguous","extra_matchedLines",
                   "extra_matchedMethods","logs","frameCalls","extra_rawLines","extra_rawCalls",
                   "edge_argument","edge_return")}]
    return obs


def generate(folder,ranks=False):
    folder.mkdir(exist_ok=False)
    homes={}
    for issue,wave in CASES.items():
        edits={int(r["id"]):r for r in table(BASE/(wave+"-edits.csv")) if r["issue"]==issue}
        legacy=wave in LEGACY
        if legacy not in homes:
            homes[legacy]=folder/("old" if legacy else "current")
            build(homes[legacy],legacy)
            if ranks:
                (homes[legacy]/"ranks.txt").touch()
        for view in (("all",) if ranks else ("all","prior")):
            data=run(homes[legacy],issue,wave,view,edits)
            encoded=json.dumps(data,sort_keys=True,separators=(",",":")).encode()
            (folder/(issue+"."+view+".gz")).write_bytes(gzip.compress(encoded,mtime=0))
            print("receipt",issue,view,sha(encoded),flush=True)


if __name__=="__main__":
    assert __debug__ and os.environ["GIT_NO_LAZY_FETCH"]=="1" and os.environ.get("WHOLE_PLACEBO")!="1"
    assert sys.argv[2:] in ([],["--ranks"])
    generate(SCRATCH/sys.argv[1],bool(sys.argv[2:]))
