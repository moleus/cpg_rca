"""Count invocations at the original branch, retaining the original Whole stream hash."""
import csv
import gzip
import hashlib
import io
import os
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

from carrier_scan import BASE, HERE, RESULTS, read, verify_graph, worker_for, write

GROUPS = ("explicit", "other_visit")
TYPES = ("source", "other_executable", "uncertain")
CONTEXTS = ("static_field","instance_field","static_block","instance_block","other")
MODES = ("values","receiver")
COLUMNS = tuple(f"{a}_{b}" for a in GROUPS for b in ("absent","present"))


def build(dest):
    original = Path(os.environ["WHOLE_CLASSES"])
    assert dest.resolve() != original.resolve()
    data = (original / "Whole.java").read_bytes()
    assert hashlib.sha256(data).hexdigest()=="1e7d90a5213ff3605a36e42cfe802bf8880d618bad3970e0ee9369c089006b10"
    src = data.decode()
    inserts = [
        ("    int current;", "    final InvokeAudit audit = new InvokeAudit(this);\n    int current;"),
        ("        int id=++next;", '        int id=++next;\n        if (op.equals("call")) audit.active=id;'),
        ("        rev.add(b,a,label);","        rev.add(b,a,label);\n        audit.edge(b,label);"),
        ("        int site=super.invoke(t,args,name);", """        int prevSite=audit.active, nargs=audit.args, nret=audit.returns;
        audit.active=audit.args=audit.returns=0;
        int site=super.invoke(t,args,name);"""),
        ("        if (explicitCalls.remove(t)) {", """        boolean observed=explicitCalls.remove(t);
        audit.record(t,site,target,e,caller,observed);
        audit.active=prevSite; audit.args=nargs; audit.returns=nret;
        if (observed) {"""),
        ("                g.inventory(u,", "                g.audit.capture(u);\n                g.inventory(u,"),
        ("            g.output();","            g.audit.finish();\n            g.output();"),
    ]
    for before, after in inserts:
        assert src.count(before)==1, before
        src=src.replace(before,after)
    (dest/"Whole.java").write_text(src)
    subprocess.run(["java","-m","jdk.compiler/com.sun.tools.javac.Main","-proc:none","-implicit:none",
                    "-sourcepath","/nonexistent-whole-graph-empty","-cp",original,"-d",dest,
                    dest/"Whole.java",HERE/"InvokeAudit.java"],check=True)
    return os.pathsep.join(map(str,(dest,original)))


class Digest:
    def __init__(self):
        self.hash=hashlib.sha256()

    def write(self,b):
        self.hash.update(b)
        return len(b)


class Audit:
    def __init__(self,worker,files,seeds,prod):
        self.cells, self.sites, self.incoming, self.methods = {}, {}, {}, {}
        self.counts=None
        self.method_sums=[0]*4
        self.visited=[set(),set()]
        digest=Digest()
        try:
            with gzip.GzipFile(filename="",fileobj=digest,mode="wb",mtime=0,compresslevel=2) as z:
                self.writer=z.write
                self.stats=worker.run(files,seeds,prod,self.accept)
        except BaseException:
            worker.proc.terminate()
            raise
        self.sha256=digest.hash.hexdigest()
        self.validate()

    def accept(self,b):
        if not b.startswith(b"IA-"):
            self.writer(b)
            if b.startswith(b"R\t"):
                r=b.decode().rstrip("\n").split("\t")
                i=int(r[1])
                assert i not in self.methods
                self.methods[i]=(r[2],int(r[10]),int(r[12]))
                for j,num in enumerate(r[5:9]):
                    self.method_sums[j]+=int(num)
            elif b.startswith((b"P\t0\t",b"P\t1\t")):
                _,m,i,_=b.split(b"\t",3)
                if int(i) in self.sites:
                    self.visited[int(m)].add(int(i))
            return
        kind,*r=b.decode().rstrip("\n").split("\t")
        if kind=="IA-cell":
            a,t,c,n=map(int,r)
            assert (a,t,c) not in self.cells
            self.cells[a,t,c]=n
        elif kind=="IA-counts":
            assert self.counts is None
            self.counts=tuple(map(int,r))
        elif kind=="IA-target":
            i=int(r[0])
            assert i not in self.incoming
            self.incoming[i]=tuple(map(int,r[1:]))
        else:
            assert kind=="IA-site"
            i,a,target,path,line,context,deferred,args,returns=r
            assert int(i) not in self.sites
            self.sites[int(i)]=dict(site=int(i),group=GROUPS[int(a)],target=int(target),file=path,
                line=int(line),context=context,in_lambda=int(deferred),arguments=int(args),returns=int(returns))

    def validate(self):
        def count(a=None,t=None,c=None):
            return sum(n for (x,y,z),n in self.cells.items() if
                       (a is None or x==a) and (t is None or y==t) and (c is None or z==c))
        assert set(self.cells)=={(a,t,c) for a in range(2) for t in range(3) for c in range(2)}
        s=Counter(self.stats)
        assert count()==s["invocations"]
        assert count(0)==s["scannedSites"] and count(1)==s["syntheticSites"]
        assert self.counts[:3]==(s["sourceInvocations"],s["edge_argument"],s["edge_return"])
        assert count(0)+s["unvisitedSites"]==s["sourceInvocations"]
        for t,(key,reduced) in enumerate(zip(("sourceCalls","otherCalls","uncertainCalls"),
                                             ("siteSource","siteOther","siteUncertain"))):
            assert count(t=t)==s[key] and count(0,t)==s[reduced]
        assert count(t=0,c=1)==s["methodEdges"]
        assert self.method_sums==[count(c=1),*[count(t=t,c=1) for t in range(3)]]
        assert set(self.incoming)<=self.methods.keys()
        assert len(self.sites)==s["sourceCalls"]-s["methodEdges"]
        assert self.visited[0]<=self.visited[1]<=self.sites.keys()
        for a in range(2):
            subset=Counter(r["target"] for r in self.sites.values() if r["group"]==GROUPS[a])
            for c in range(2):
                assert sum(ns[2*a+c] for ns in self.incoming.values())==count(a,0,c)
            assert subset==Counter({i:v[2*a] for i,v in self.incoming.items()})
        for i,r in self.sites.items():
            assert 0<i<=s["nodes"] and r["target"] in self.methods
            if r["group"]=="explicit":
                assert r["context"] in CONTEXTS and r["line"]>0
            else:
                assert r["context"]=="unclassified"
            assert r["returns"] in (0,1)


def report(key,g,meta,labels):
    sites,cells,contexts,targets=[],[],[],[]
    ids=defaultdict(list)
    for i,(name,_,_) in g.methods.items():
        if name in labels:
            ids[name].append(i)
    assert ids.keys()==labels and all(len(v)==1 for v in ids.values())
    for i,r in sorted(g.sites.items()):
        method=g.methods[r["target"]][0]
        sites.append(dict(issue=key,**r,method=method,edited=int(method in ids),
                          values_seen=int(i in g.visited[0]),receiver_seen=int(i in g.visited[1])))
    for (a,t,c),n in sorted(g.cells.items()):
        cells.append(dict(issue=key,group=GROUPS[a],target=TYPES[t],caller=c,visits=n))
    for k in CONTEXTS:
        group=[r for r in sites if r["context"]==k]
        contexts.append(dict(issue=key,context=k,sites=len(group),targets=len({r["target"] for r in group}),
            edited_sites=sum(r["edited"] for r in group),deferred=sum(r["in_lambda"] for r in group),
            arguments=sum(r["arguments"] for r in group),returns=sum(r["returns"] for r in group),
            with_transfer=sum(bool(r["arguments"] or r["returns"]) for r in group),
            values_seen=sum(r["values_seen"] for r in group),receiver_seen=sum(r["receiver_seen"] for r in group)))
    for name in sorted(ids):
        i,=ids[name]
        _,val,rec=g.methods[i]
        counts=dict(zip(COLUMNS,g.incoming.get(i,(0,0,0,0)),strict=True))
        targets.append(dict(issue=key,id=i,method=name,**counts,values=val,receiver=rec))
    fields=("parent","manifest","digest","sha256","parsed","methods","nodes","edges","invocations",
            "sourceInvocations","unvisitedSites","scannedSites","syntheticSites","siteSource","siteOther",
            "siteUncertain","sourceCalls","otherCalls","uncertainCalls","methodEdges","edge_argument",
            "edge_return","syntax","diagnostics")
    receipt=dict(issue=key,**{k:meta[k] for k in fields},repeated=g.counts[3])
    return receipt,cells,contexts,targets,sites


def compress(path,sites):
    with path.open("wb") as stream,gzip.GzipFile(filename="",fileobj=stream,mode="wb",mtime=0) as z, \
         io.TextIOWrapper(z,encoding="utf-8",newline="") as f:
        out=csv.DictWriter(f,fieldnames=sites[0],delimiter="\t",lineterminator="\n")
        out.writeheader()
        out.writerows(sites)


def run(dest):
    from atlas.ninth_graph import wave, observations, sources, production_for, prod
    assert wave=="fifteenth"
    keys=sorted(r["issue"] for r in read(RESULTS/"transfer/cases.csv"))
    census={r["issue"]:r for r in read(HERE.parent/"results/fifteenth-census.csv")}
    meta={r["issue"]:r for r in read(BASE/"graphs.csv") if r["view"]=="all"}
    labels=defaultdict(set)
    with gzip.open(BASE/"targets.tsv.gz","rt") as f:
        for r in csv.DictReader(f,delimiter="\t"): labels[r["issue"]].add(r["method"])
    assert len(keys)==8 and sum(len(labels[k]) for k in keys)==20
    tables={name:[] for name in ("graphs","cells","contexts","targets","sites")}
    with tempfile.TemporaryDirectory() as tmp:
        cp=build(Path(tmp))
        for key in keys:
            seeds=observations(key,"all")
            worker=worker_for(cp)
            try:
                g=Audit(worker,sources(census[key]),seeds,production_for(wave,prod))
            finally:
                worker.close()
            ref=meta[key]
            verify_graph(g,ref,census[key],seeds)
            assert g.sha256==ref["sha256"], (key,g.sha256,ref["sha256"])
            for name,value in g.stats.items():
                assert str(value)==(ref[name] or "0"),(key,name,value,ref[name])
            for table,rows in zip(tables.values(),report(key,g,ref,labels[key]),strict=True):
                table.extend([rows] if isinstance(rows,dict) else rows)
            print(key,g.stats["parsed"],g.stats["methods"],g.cells[0,0,0],g.cells[1,0,0],g.counts[-1],flush=True)
            del g
    assert sum(int(r["parsed"]) for r in tables["graphs"])==15510
    assert len(tables["targets"])==20 and len(tables["cells"])==96
    for name,rows in tables.items():
        if name=="sites":compress(dest/"sites.tsv.gz",rows)
        else:write(dest/(name+".csv"),rows)
    with (dest/"edited-sites.csv").open("w",newline="") as stream:
        out=csv.DictWriter(stream,fieldnames=tables["sites"][0],lineterminator="\n")
        out.writeheader()
        out.writerows(r for r in tables["sites"] if r["edited"])


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    run(Path(sys.argv[2]))
