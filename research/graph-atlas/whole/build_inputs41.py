"""Static source-language, generator and build descriptors from six verified parent trees."""
import csv
from hashlib import sha1,sha256
import os
from pathlib import Path
import subprocess
import sys

R=Path(os.environ["R"])
ROOT=R/"whole/results"
CACHE=Path(os.environ["W"])/"twentieth"
AUX=Path(os.environ["SITES41"]).parent/"build-inputs20"
LANGUAGES=set(".scala .groovy .clj .cljs .kt .kts .aj .ceylon .gvy .gscala .gsp .java.in .java.template".split())
SCHEMAS=set(".proto .thrift .avsc .avpr .avdl .fbs .idl .xsd .wsdl .jj .g4 .jjt .vm .template .xjb .binding .jflex .y .cup .dtd".split())


def category(path):
    name=Path(path).name.lower()
    if name=="pom.xml" or name.endswith((".gradle",".gradle.kts")) or name.startswith("build") and name.endswith(".xml"):
        return "build"
    if any(name.endswith(s) for s in LANGUAGES):
        return "language"
    if any(name.endswith(s) for s in SCHEMAS):
        return "schema"
    if name.endswith((".xml",".properties",".toml",".ivy")):
        return "config"


def snapshots():
    cases={r["issue"] for r in csv.DictReader(open(ROOT/"slots40-member/first.csv"))}
    assert len(cases)==6
    graphs=[r for r in csv.DictReader(open(ROOT/"twentieth/graphs.csv")) if r["view"]=="all" and r["issue"] in cases]
    assert len(graphs)==6 and len({r["repo"] for r in graphs})==4
    return graphs


def get(cmd,*args,data=None):
    return subprocess.check_output(cmd+list(args),input=data)


def blobs(cmd,ids):
    with subprocess.Popen(cmd+["cat-file","--batch"],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as p:
        for oid in sorted(ids):
            p.stdin.write(oid.encode()+b"\n")
            p.stdin.flush()
            actual,kind,size=p.stdout.readline().split()
            assert actual.decode()==oid and kind==b"blob"
            raw=p.stdout.read(int(size))
            assert len(raw)==int(size) and p.stdout.read(1)==b"\n"
            assert sha1(b"blob "+size+b"\0"+raw).hexdigest()==oid
            yield oid,raw
        p.stdin.close()
        assert p.wait()==0


def load(g,online=False):
    repo=g["repo"]
    cmd=["git","-C",CACHE/(repo+".git")]
    assert get(cmd,"rev-parse",g["parent"]+"^{tree}").decode().strip()==g["tree"]
    selected={}
    for entry in get(cmd,"ls-tree","-rz","--full-tree",g["tree"]).split(b"\0"):
        if not entry:continue
        meta,path=entry.decode().split("\t",1)
        mode,kind,oid=meta.split()
        if mode not in ("100644","100755") or not category(path):continue
        assert path not in selected and kind=="blob"
        selected[path]=oid
    assert selected
    ids=sorted(set(selected.values()))
    def absent(base,values):
        if not values:return []
        states=get(base,"cat-file","--batch-check=%(objectname) %(objecttype)",data=("".join(i+"\n" for i in values)).encode())
        return [i for i,line in zip(values,states.decode().splitlines(),strict=True) if line==i+" missing"]
    local=absent(cmd,ids)
    extra=AUX/(repo+".git")
    aux=["git","-C",extra]
    if local and online:
        if not extra.is_dir():
            extra.parent.mkdir(exist_ok=True,parents=True)
            subprocess.run(["git","init","-q","--bare",extra],check=True)
        missing=absent(aux,local)
        if missing:
            subprocess.run(aux+["-c","http.version=HTTP/1.1","-c","fetch.negotiationAlgorithm=noop",
                           "fetch","--quiet","--no-tags","--no-auto-maintenance","--no-write-fetch-head","--stdin",
                           "https://github.com/apache/"+repo+".git"],
                           input=("".join(i+"\n" for i in missing)).encode(),check=True)
    data=dict(blobs(cmd,set(ids)-set(local)))
    if local:
        data.update(blobs(aux,local))
    assert data.keys()==set(ids)
    return {path:(oid,data[oid]) for path,oid in sorted(selected.items())}


def record(g,items):
    combined=sha256()
    for path,(oid,raw) in sorted(items.items()):
        combined.update((oid+" "+sha256(raw).hexdigest()+" "+path+"\n").encode())
    return dict(issue=g["issue"],repo=g["repo"],parent=g["parent"],tree=g["tree"],paths=len(items),
                **{kind:sum(category(p)==kind for p in items) for kind in ("language","schema","build","config")},
                manifest=combined.hexdigest())


if __name__=="__main__":
    assert __debug__ and sys.argv[1:] in (["fetch"],["check"])
    assert os.environ["ATLAS_INTAKE"]=="twentieth" and os.environ["GIT_NO_LAZY_FETCH"]=="1"
    output=None
    for g in snapshots():
        row=record(g,load(g,sys.argv[1]=="fetch"))
        if output is None:
            output=csv.DictWriter(sys.stdout,fieldnames=row,lineterminator="\n")
            output.writeheader()
        output.writerow(row)
