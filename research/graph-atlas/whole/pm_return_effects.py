"""Check the first stored predecessor and each unrestricted compatible alternative."""
import gzip
import sys
from pathlib import Path
from collections import Counter,defaultdict

from pm_frames import DEST,RESULTS,work,read,keyed,sha,write

OUT=RESULTS/"pm-returns"
VIEWS=("original","consistent","no_storage")


def original(case,k,targets):
    path=work(case["wave"])/("prospective-"+case["wave"])/"graphs-all"/(k+".all.tsv.gz")
    with gzip.open(path,"rb") as f:
        blob=f.read()
    assert sha(blob)==case["original_stream"]
    parent,ends={},{}
    for b in blob.splitlines():
        if b.startswith(b"P\t1\t"):
            _,_,i,p,t,_=b.split(b"\t",5)
            parent[int(i)]=(int(p),t.decode())
        elif b.startswith(b"R\t"):
            r=b.decode().split("\t")
            if r[1] in targets:
                ends[r[1]]=int(r[13])
                assert int(r[12])==int(targets[r[1]]["receiver_before"])
    assert set(ends)==set(targets)
    return parent,ends


def describe(p,view):
    stack=[]
    fields=matched=mismatch=repeated=0
    visited=set()
    for i,(v,m,line,rel,site,caller,where) in enumerate(p):
        repeated+=v in visited
        visited.add(v)
        if rel in ("load","store"):
            fields+=1
            stack.clear()
        if rel in ("argument","return"):
            assert int(site)>0 and int(caller)>0
            if rel=="argument":
                stack.append(site)
            else:
                assert site==p[i+1][0]
                if stack:
                    if stack.pop()==site:
                        matched+=1
                    else:
                        mismatch+=1
        else:
            assert site=="0"
    if view>0:
        assert not mismatch and not matched
    if view==2:
        assert not fields
    return dict(storage=fields,matches=matched,mismatches=mismatch,repeats=repeated)


def assess(root):
    graphs=keyed(DEST/"graphs.csv")
    labels=defaultdict(dict)
    for r in read(DEST/"edits.csv"):
        if r["primary"]=="1":
            labels[r["issue"]][r["id"]]=r
    assert len(labels)==25
    inventory,cases,edits,paths,edges=[],[],[],[],[]
    for k,targets in labels.items():
        g=graphs[k]
        head=dict(wave=g["wave"],issue=k)
        parent,ends=original(g,k,targets)
        dest=root/"return-observer"/(k+".gz")
        blob=dest.read_bytes()
        assert sha(blob)==dest.with_suffix(".sha").read_text()
        seen=[set() for _ in VIEWS]
        rec=dict(**head,graph=g["digest"],stream=g["original_stream"],witnesses=sha(blob))
        keep={}
        with gzip.open(dest,"rt") as f:
            tag,args,returns,seeds=next(f).strip().split("\t")
            assert tag=="CHECK"
            rec.update(arguments=int(args),returns=int(returns),seeds=int(seeds))
            for line in f:
                s=line.rstrip("\n").split("\t")
                view=int(s[1])
                name=VIEWS[view]
                if s[0]=="END":
                    assert len(seen[view])==int(s[3])
                    rec[name+"_states"]=int(s[2])
                    rec[name+"_methods"]=len(seen[view])
                    continue
                assert s[0]=="PATH" and s[2] not in seen[view]
                i=s[2]
                seen[view].add(i)
                if i not in targets:
                    continue
                p=[e.split(":") for e in s[5:]]
                assert len(p)==int(s[3])+1 and p[0][1]==i and p[-1][3]=="seed"
                if not view and len(p)<=25:
                    assert int(p[0][0])==ends[i]
                    for point,nxt in zip(p,p[1:]):
                        assert parent[int(point[0])]==(int(nxt[0]),point[3])
                    assert parent[int(p[-1][0])][0]==0
                row=dict(**head,id=i,view=name,distance=len(p)-1,**describe(p,view))
                assert bool(int(s[4])&4)==bool(row["matches"]+row["mismatches"])
                assert bool(int(s[4])&8)==bool(row["repeats"])
                paths.append(row)
                keep[i,view]=row
                for j,(v,owner,ln,rel,site,caller,where) in enumerate(p):
                    edges.append(dict(**head,id=i,view=name,step=j,node=v,owner=owner,line=ln,
                                      relation=rel,site=site,caller=caller,call_line=where))
        assert seen[2]<=seen[1]<=seen[0] and rec["seeds"]==sum(not x[0] for x in parent.values())
        inventory.append(rec)
        local=[]
        for i,r in targets.items():
            first=keep.get((i,0),{})
            d=[keep.get((i,j),{}).get("distance",-1) for j in range(3)]
            saved=0<d[0]<=24
            assert d[0]==int(r["deep_receiver_before"]) and (d[0] if saved else -1)==int(r["receiver_before"])
            assert d[1]<0 or 0<d[0]<=d[1]
            assert d[2]<0 or 0<d[1]<=d[2]
            invalid=bool(first.get("mismatches"))
            if d[0]>0 and not invalid:
                assert d[0]==d[1]
            e=dict(**head,id=i,original=d[0],consistent=d[1],no_storage=d[2],
                   saved=int(saved),without_storage=int(saved and not first["storage"]),
                   crossed=int(saved and invalid),first_valid=int(saved and not invalid),
                   restored24=int(saved and invalid and 0<d[1]<=24),
                   restored_later=int(saved and invalid and d[1]>24),
                   lost=int(saved and d[1]<0),valid24=int(0<d[1]<=24),deep=int(d[1]>0))
            edits.append(e)
            local.append(e)
        cases.append(dict(**head,edits=len(local),**{c:int(any(r[c] for r in local)) for c in
                      ("saved","first_valid","valid24","deep")},original_deep=int(any(r["original"]>0 for r in local))))
    for name,rows in (("graphs",inventory),("cases",cases),("edits",edits),("paths",paths),("edges",edges)):
        write(OUT/(name+".csv"),rows)
    for name,rows in (("cases",cases),("edits",edits),("no_storage",[r for r in edits if r["without_storage"]])):
        print(name,len(rows),{c:sum(r[c] for r in rows) for c in ("saved","first_valid","valid24","deep")})
    print("checked",sum(r["arguments"] for r in inventory),sum(r["returns"] for r in inventory))


if __name__=="__main__":
    assert __debug__ and len(sys.argv)==2
    assess(Path(sys.argv[1]))
