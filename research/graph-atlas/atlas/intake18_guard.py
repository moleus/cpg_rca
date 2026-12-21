"""Restrict a fresh replay to checked pre-fix inputs, score code and static compiler."""
import json
import os
import subprocess
import sys
from pathlib import Path

from .ninth_graph import cache
from .intake18_predict import FOLDER, LOCK, MODELS, OUTPUTS, WAVE, check_lock, collect, receipt_files, transfer


def sealed(revision):
    assert len(revision)==40 and all(c in "0123456789abcdef" for c in revision)
    subprocess.run(["git","merge-base","--is-ancestor",revision,"HEAD"],check=True)
    for name in (*OUTPUTS,"eligibility","root-counts","masks","families","streams","graphs",
                 "methods.tsv.xz","source-content","engine.sha256"):
        path=FOLDER/(name if name.endswith(("xz","sha256")) else name+".csv")
        original=subprocess.check_output(["git","show",revision+":research/graph-atlas/whole/results/eighteenth/"+path.name])
        assert original==path.read_bytes(),name
    subprocess.run(["sha256sum","--quiet","-c",FOLDER/"engine.sha256"],check=True)


def guarded(keep=False):
    check_lock()
    body=Path(os.environ["BODY_CACHE"])
    observed=body/(WAVE+"-observed.gz")
    src=body/WAVE/"source.csv"
    keys=set(transfer.indexed(src)) if src.is_file() else set()
    census=Path("results/eighteenth-census.csv")
    pins=transfer.indexed(census)
    commands=set()
    for k in keys:
        pin=pins[k]
        git=("git","-C",str(cache/(pin["repo"]+".git")))
        commands.update({git+("rev-parse",pin["parent"]+"^{tree}"),
                         git+("ls-tree","-rz","--full-tree",pin["tree"]),git+("cat-file","--batch")})
    cp=os.pathsep.join([os.environ["DIAGNOSTIC_CLASSES"],os.environ["WHOLE_CLASSES"]])
    compiler=("java","-Xmx"+os.environ.get("DIAGNOSTIC_HEAP","6500m"),
              "-Xss4m","-XX:ActiveProcessorCount=3","-XX:+UseParallelGC","-cp",cp,"DiagnosticRules")
    commands.add(compiler)
    allowed={census,observed,LOCK,*(Path(line.split("  ",1)[1]) for line in LOCK.read_text().splitlines())}
    if keys:
        allowed.update({src,FOLDER/"methods.tsv.xz",*(body/WAVE/(k+".npz") for k in keys)})
    allowed={p.resolve() for p in allowed}
    opened,calls=set(),[]
    collecting=True

    def audit(event,args):
        if not collecting:
            return
        if event=="open" and isinstance(args[0],(str,bytes)):
            p=Path(os.fsdecode(args[0])).resolve()
            if p in allowed:
                opened.add(p)
            elif p.suffix in {".csv",".gz",".xz",".npz",".tsv",".json",".db",".zst",".zip",".sha256"}:
                raise RuntimeError(f"Unregistered data input {p}")
        if event=="subprocess.Popen":
            command=tuple(map(os.fsdecode,args[1]))
            if command not in commands:
                raise RuntimeError("Unexpected subprocess")
            calls.append(command)

    sys.addaudithook(audit)
    data,vectors=collect(keep)
    collecting=False
    assert opened==allowed and calls.count(compiler)==sum(r["trigger"] for r in data["compiler"])
    assert len(data["predictions"])==len(keys)*len(MODELS)
    receipt_files(data)
    print("verified",len(opened),"inputs",len(data["predictions"]),"vectors",calls.count(compiler),"compiler passes")
    return vectors


if __name__=="__main__":
    assert __debug__ and len(sys.argv)==3
    if sys.argv[2]!="local":
        sealed(sys.argv[2])
    guarded()
