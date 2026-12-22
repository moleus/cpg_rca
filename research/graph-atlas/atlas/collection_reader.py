"""Private source adapter for the label-free 10 + 4 experiment."""
import hashlib
import json
import os
import struct
import subprocess
import sys
from collections import Counter
from pathlib import Path

from .diagnostic_rules import encode
from .ninth_graph import by_key, prod, production_for, sources, wave
from routes_seal import RESULTS, batches, panel, read, sha

KINDS = ("same","different","unknown","external")
READS = set("each get contains containsKey containsValue forEach getOrDefault isEmpty size iterator stream entrySet keySet values peek".split())
WRITES = set("add addAll put putIfAbsent set putAll offer push".split())


def keys():
    if wave=="eighteenth":
        return {r["issue"] for r in read(RESULTS/wave/"predictions.csv")}
    assert wave=="seventeenth"
    return {k for k,r in panel().items() if r["wave"]==wave}


def compiler(files,roots,product):
    cp = os.pathsep.join([os.environ["COLLECTION_CLASSES"],os.environ["WHOLE_CLASSES"]])
    args = ["java","-Xmx3072m","-Xss4m","-XX:ActiveProcessorCount=2","-cp",cp,"CollectionOrigins"]
    with subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as p:
        p.stdin.write(struct.pack(">i",len(roots)))
        for i in sorted(roots):
            p.stdin.write(struct.pack(">i",i))
        p.stdin.write(struct.pack(">i",len(files)))
        for path,data in sorted(files.items()):
            p.stdin.write(encode(path))
            p.stdin.write(struct.pack(">i",int(product(path))))
            p.stdin.write(encode(data))
        p.stdin.close()
        values = p.stdout.read()
        assert p.wait()==0
    return values


def validate(values,roots,decl,order,paths):
    records,stats = [],{}
    lines = values.decode().splitlines()
    tag,n,m,nr,syntax,errors,digest = lines.pop().split("\t")
    assert tag=="D" and int(n)==paths and int(m)==len(decl) and int(nr)==len(roots) and digest==order
    for line in lines:
        tag,*row = line.split("\t")
        if tag=="C":
            k,c = row
            assert k not in stats and k in (*KINDS,"reader","writer","readerUnresolved","writerUnresolved")
            stats[k]=int(c)
            continue
        assert tag=="W" and not stats
        kind,r,w,rl,wl,a,b,op,act = row
        r,w,rl,wl,a,b = map(int,(r,w,rl,wl,a,b))
        assert kind in KINDS and op in READS and act in WRITES
        assert r in roots and w not in roots and 0<w<=len(decl) and decl[w-1][3]=="1"
        assert 0<=a<=len(decl) and 0<=b<=len(decl)
        assert (kind=="same")==bool(a and a==b)
        if kind=="different":
            assert not a or not b or a!=b
        if kind in ("unknown","external"):
            assert not a or not b
        for mid,loc in [(r,rl),(w,wl)]:
            start,end = map(int,decl[mid-1][2].rsplit(":",1)[1].split()[0].split("-"))
            assert start<=loc<=end
        records.append(dict(kind=kind,reader=r,writer=w,read_line=rl,write_line=wl,
                            read_getter=a,write_getter=b,read_action=op,write_action=act))
    counts = Counter(r["kind"] for r in records)
    for k in KINDS:
        assert counts[k]==stats.get(k,0)
    return dict(order=order,paths=paths,methods=len(decl),roots=len(roots),syntax=syntax,errors=errors,
                output=sha(values),**{x:stats.get(x,0) for x in
                ("reader","writer","readerUnresolved","writerUnresolved",*KINDS)}),records


def process(out):
    selected = keys()
    assert len(selected)==(10 if wave=="seventeenth" else 4)
    graphs = {r["issue"]:r for r in read(RESULTS/wave/"graphs.csv") if r["view"]=="all"}
    refs = {r["issue"]:r for r in read(RESULTS/wave/"source-content.csv")}
    pins = by_key(wave+"-census")
    product = production_for(wave,prod)
    out.mkdir(exist_ok=True,parents=True)
    for k,rows in batches(wave,selected):
        selected.remove(k)
        g,p = graphs[k],pins[k]
        assert p["parent"]==g["parent"] and p["java_manifest_sha256"]==g["manifest"]
        files = sources(p)
        d = hashlib.sha256()
        for name,data in sorted(files.items()):
            d.update(name.encode()+b"\0"+hashlib.sha256(data).digest())
        ref = refs[k]
        assert d.hexdigest()==ref["path_content_sha256"] and len(files)==int(g["parsed"])
        decl = [r for r in rows if not r[1].startswith("u")]
        assert len(decl)==int(g["methods"])
        for i,r in enumerate(decl,1):
            assert int(r[1])==i and int(r[3])==int(product(r[2].rsplit(":",1)[0]))
        roots = {int(r[1]) for r in rows if int(r[15])>0}
        order = sha("".join(r[1]+"\t"+r[2]+"\n" for r in decl).encode())
        file = out/(k+".txt")
        if not file.exists():
            raw = compiler(files,roots,product)
            file.write_bytes(raw)
        del files
        stats,marks = validate(file.read_bytes(),roots,decl,order,int(g["parsed"]))
        assert int(stats["syntax"])==int(g["syntax"] or 0)
        data = dict(wave=wave,issue=k,graph=g["digest"],manifest=g["manifest"],**stats)
        (out/(k+".json")).write_text(json.dumps([data,marks]))
        print(k,stats["methods"],len(roots),len(marks),flush=True)
    assert not selected


if __name__=="__main__":
    assert __debug__
    process(Path(sys.argv[2]))
