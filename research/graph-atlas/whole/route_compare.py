"""Reconcile earlier line witnesses and score pre-published alternative paths."""
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from route_graph import Graph, chain
from route_repair import DEST, KINDS, OUT, POLICIES, SOURCES, W
from routes_evaluate import BASES, LINE, batches, checked, published, read, sha, summaries, write


def assessments(cache):
    rs = {(r["issue"],r["policy"],r["model"],r["arm"]):r for r in read(DEST/"scores.csv")}
    cohort = {k for k,p,m,a in rs}
    assert len(rs)==1540 and len(cohort)==10
    scores = {}
    for k,rows in batches(W,cohort):
        order = sha("".join("\t".join(r[:3])+"\n" for r in rows).encode())
        ids = [r[1] for r in rows]
        with np.load(cache/W/(k+".npz"),allow_pickle=False) as f:
            for m in BASES:
                base = f[m]
                for p in POLICIES:
                    for a in ("base",*KINDS):
                        item = rs[k,p,m,a]
                        assert item["order"]==order and len(ids)==len(set(ids))==int(item["pool"])
                        v = checked(base,ids,item)
                        scores[k,p,m,a] = (ids,v)
    assert scores.keys()==rs.keys()
    print("ALL_1540_VERIFIED",flush=True)
    labels = [r for r in read(OUT/"edits.csv") if r["wave"]==W]
    assert len(labels)==48
    output = defaultdict(list)
    for p in POLICIES:
        matched,cases = [],[]
        for r in labels:
            k,m,i = (r[c] for c in ("issue","model","id"))
            e = dict(policy=p,**{c:r[c] for c in ("wave","repo","issue","model","id","role")})
            for a in ("base",*KINDS):
                ids,v = scores[k,p,m,a]
                e[a] = int((v>=v[ids.index(i)]).sum())
                if p=="stored" or a=="base":
                    assert e[a]==int(r[a])
            matched.append(e)
        for k in sorted(cohort):
            for m in BASES:
                for view in ("all","behavior"):
                    group = [r for r in matched if r["issue"]==k and r["model"]==m and
                             (view=="all" or r["role"]==view)]
                    repo = next(r["repo"] for r in matched if r["issue"]==k)
                    cases.append(dict(policy=p,wave=W,repo=repo,issue=k,model=m,view=view,keys=len(group),
                        **{a:min((r[a] for r in group),default=0) for a in ("base",*KINDS)}))
        info = {(k,m,a):r for (k,v,m,a),r in rs.items() if v==p}
        output["edits"].extend(matched)
        output["cases"].extend(cases)
        output["summary"].extend(dict(policy=p,**r) for r in summaries(cases,matched,info,("base",*KINDS)))
    for name,rows in output.items():
        write(DEST/(name+".csv"),rows)


def contact(cache,work,private):
    prev = {(r["issue"],int(r["id"])):r for r in read(LINE/"witnesses.csv")}
    original = defaultdict(list)
    for r in read(LINE/"hops.csv"):
        original[r["issue"],int(r["id"])].append(r)
    saved = {(r["issue"],int(r["id"])):r for r in read(private/"distances.csv")}
    sites,contacts,hops = [],[],[]
    for k in sorted({k for k,i in prev}):
        g = Graph(k,W,cache/W/"dumps",work)
        prior = g.verify_stream("prior")
        roots = {n for n,(p,e) in g.prior_trees[4].items() if not p}
        tests = {a:g.checked(a) for a in ("raw_exact","log","exact","raw_methods","deep_receiver")}
        tests["prior"] = g.walk(roots)
        sites.append(dict(issue=k,observed=len(g.observed),log=len(g.log),prior=len(roots),exact=len(g.exact),
            raw=len(g.raw),only_exact=len(g.exact-g.raw),only_raw=len(g.raw-g.exact),
            distance_differences=sum(tests["raw_exact"][0].get(i)!=tests["exact"][0].get(i) for i in g.methods)))
        for key in sorted(t for t in prev if t[0]==k):
            target = prev[key]
            i = key[1]
            d = {a:best.get(i,(-1,0))[0] for a,(best,via) in tests.items()}
            assert d["prior"]==prior[i][8]
            for a in SOURCES:
                assert d[a]==int(saved.get(key,{}).get(a,-1))
            for a in ("raw_exact","raw_methods","deep_receiver"):
                assert d[a]==int(target[a])
            if d["raw_exact"]>=0:
                earlier = original.pop(key)
                path = chain(tests["raw_exact"][1],tests["raw_exact"][0][i][1])
                assert len(path)==len(earlier)
                for step,((n,rel),r) in enumerate(zip(path,earlier)):
                    ln,m,op,_,decl,_ = g.nodes[n]
                    assert [int(r[c]) for c in ("step","node","line","owner","decl")]==[step,n,ln,m,decl]
                    assert r["op"]==op and (step==0 or r["edge"]==rel)
                    assert int(r["exact"])==int(n in g.raw)
                    assert int(r["via_methods"])==tests["raw_methods"][1].get(n,(-1,))[0]
                    assert int(r["via_receiver"])==tests["deep_receiver"][1].get(n,(-1,))[0]
            if target["edited"]!="1":
                continue
            contacts.append(dict(issue=k,id=i,**d))
            for a in SOURCES:
                if d[a]<0:
                    continue
                best,via = tests[a]
                for j,(n,edge) in enumerate(chain(via,best[i][1])):
                    ln,m,op,_,decl,_ = g.nodes[n]
                    hops.append(dict(issue=k,id=i,source=a,step=j,node=n,method=m,line=ln,op=op,decl=decl,edge=edge))
        print(k,len(contacts),flush=True)
        del g
    assert not original and len(contacts)==24 and len(sites)==10
    for name,data in (("coverage",sites),("contacts",contacts),("hops",hops)):
        write(DEST/(name+".csv"),data)


if __name__=="__main__":
    assert __debug__ and len(sys.argv)==5
    published(sys.argv[1],DEST,("paths","search","scores"))
    assessments(Path(sys.argv[2]))
    contact(*map(Path,sys.argv[2:]))
