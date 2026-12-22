"""Reproduce JDK21 VirtualScanner failures, with no change to sources or graph code."""
import ast
import contextlib
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from atlas.fourteenth_parser import parse
from atlas import ninth_graph as engine
from atlas.ninth import dest, wave, write_csv

BASE=Path(os.environ["PM_PARSER"])
ENUM="70e6061f6881b56bdad48b6c819550fa20a5707f6ab4ba6a54f14d380fb3baad"
FIX="e545981a424914df4ff3a3f9f0e40a06e6c95198bfcc276218059bab25765698"


@contextlib.contextmanager
def parser(tag):
    assert not os.getenv("JAVA_TOOL_OPTIONS") and tag in ("stock",FIX,ENUM)
    if tag!="stock":
        root=BASE if tag==FIX else Path(os.environ["N"])/"enum"
        [patch]=root.rglob("*.class")
        assert patch.name==("VirtualParser$VirtualScanner.class" if tag==FIX else "MemberEnter.class")
        assert hashlib.sha256(patch.read_bytes()).hexdigest()==tag
        os.environ["JAVA_TOOL_OPTIONS"]="--patch-module=jdk.compiler="+str(root)
    try:
        yield
    finally:
        os.environ.pop("JAVA_TOOL_OPTIONS",None)


def statuses():
    with (dest/"parser.csv").open() as f:
        rows=list(csv.DictReader(f))
    out={r["issue"]:r["parser"] for r in rows}
    assert len(out)==len(rows)==70 and set(out.values())=={FIX,ENUM,"stock"}
    return out


def probe(pins,log):
    lines=log.read_text().splitlines()
    failure=next(x for x in reversed(lines) if x.startswith("RuntimeError: ["))
    ordered=ast.literal_eval(failure.split(": ",1)[1])
    keys=set(ordered)
    modes=[FIX if "VirtualScanner.errPos(" in x else ENUM for x in lines
           if "VirtualScanner.errPos(" in x or "Attr.attribIdentAsEnumType(" in x]
    failed=dict(zip(ordered,modes,strict=True))
    assert len(failed)==len(ordered)
    assert keys==set(pins)-{p.name.split(".")[0] for p in (dest/"graphs-prior").glob("*.all.json")}
    classes=os.environ["WHOLE_CLASSES"]
    probe=dest/"parser-classes"
    subprocess.run(["javac","-proc:none","-cp",classes,"-d",probe,"whole/FourteenthParser.java"],check=True)
    reports=[]
    bad=[]
    for k,p in pins.items():
        failures=0
        if failed.get(k)==FIX:
            files=engine.sources(p)
            def examine(tag,subset):
                with parser(tag):
                    worker=subprocess.Popen(["java","-Xmx768m","-Xss4m","-XX:ActiveProcessorCount=1",
                        "-cp",str(probe)+os.pathsep+classes,"FourteenthParser"],
                        stdin=subprocess.PIPE,stdout=subprocess.PIPE)
                failed=[name for name in subset if not parse(worker,name,files[name])]
                worker.stdin.write(b"\0"*4)
                worker.stdin.close()
                assert worker.wait()==0
                return failed
            broken=examine("stock",sorted(files))
            assert broken and not examine(FIX,broken)
            for name in broken:
                b=files[name]
                oid=hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
                bad.append(dict(issue=k,path=name,blob=oid))
            failures=len(broken)
            del files
        reports.append(dict(issue=k,repo=p["repo"],files=p["regular_java"],scanner_files=failures,
                            stock_failure=int(k in keys),
                            parser=failed.get(k,"stock")))
    write_csv(dest/"parser.csv",reports)
    write_csv(dest/"parser-recovery.csv",bad)
    print("verified scanner failures",len(keys),len(bad),flush=True)


def version():
    sha=hashlib.sha256()
    for path in [Path(engine.__file__),Path("whole/worker.py"),Path("whole/source.py"),
                 Path("atlas/target_paths.py"),Path("atlas/legacy-production.txt"),
                 *sorted(Path(os.environ["WHOLE_CLASSES"]).glob("*.class"))]:
        sha.update(hashlib.sha256(path.read_bytes()).digest())
    return sha.hexdigest()


def retry():
    assert wave=="nineteenth" and not os.getenv("WHOLE_PLACEBO")
    pins=engine.by_key(wave+"-census")
    assert len(pins)==70
    if not (dest/"parser-recovery.csv").exists():
        probe(pins,Path(sys.argv[2]))
    tags=statuses()
    fingerprint=version()
    for mode in ("prior","all"):
        for tag in (ENUM,FIX,"stock"):
            with parser(tag):
                worker=engine.Worker(heap=5400,cpus=3,extra=True,log_info=True)
                try:
                    for k,p in pins.items():
                        if tags[k]!=tag:
                            continue
                        folder=dest/("graphs-"+mode)
                        info=folder/(k+".all.json")
                        if mode=="prior" and tag=="stock":
                            assert json.loads(info.read_bytes())["version"]==fingerprint
                        old=info.read_bytes() if info.exists() else None
                        print("start",k,mode,tag,flush=True)
                        data=engine.build(worker,p,mode,fingerprint)
                        assert old is None or old==info.read_bytes()
                        assert data["parsed"]==int(p["regular_java"])
                finally:
                    worker.close()
        print(mode,"complete",flush=True)


if __name__=="__main__":
    assert __debug__ and len(sys.argv)==3
    retry()
