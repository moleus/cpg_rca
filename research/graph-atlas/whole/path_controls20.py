"""Descriptive negative control. No predictions or scores are generated.

Replace edit locations uniformly without replacement, separately within each
report and each stratum. Keep the graph, sources, observations and cardinalities
fixed. Conditioning on mixed call distance uses the original complete input.
"""
from collections import Counter,defaultdict
import csv
import hashlib
import lzma
from math import comb,fsum,prod
import numpy as np
from whole import offline20 as off,order20

ROOT=off.BASE/"context"


def expected(n,k,m):
    """Probability at least one of m selected positions belongs to k of n."""
    assert 0<=k<=n and 0<=m<=n
    total=comb(n,m)
    return (total-comb(n-k,m))/total


def vectors():
    with lzma.open(ROOT/"depths.xz","rb") as f:
        for record in off.table("context/checks"):
            n=int(record["methods"])
            data=f.read(4+(4+n)*len(off.VIEWS))
            assert hashlib.sha256(data).hexdigest()==record["depths"]
            yield record["issue"],{v:np.frombuffer(data,"i1",count=n,offset=8+(n+4)*j)
                                  for j,v in enumerate(off.VIEWS)}
        assert not f.read(1)


def measurements():
    edits=defaultdict(list)
    for r in off.table("evaluation/edits"):
        edits[r["issue"]].append(int(r["id"])-1)
    cases=off.keys("evaluation/cases")
    counts=off.keys("context/cases")
    sizes={}
    with lzma.open(order20.OUT,"rb") as f:
        for a,b in order20.records():
            n=int(a["methods"])
            assert n==int(a["pool"])
            raw=f.read(8*n)
            assert hashlib.sha256(raw).hexdigest()==a["distances"]
            steps=np.frombuffer(raw,"<i4").reshape(2,n)[0]
            role=np.frombuffer(f.read(n),"u1")
            assert len(f.read(8*n))==8*n
            sizes[a["issue"]]=(steps,role)
        assert not f.read(1)
    assert cases.keys()==counts.keys()==sizes.keys()
    for key,views in vectors():
        case=cases[key]
        steps,attrs=sizes[key]
        ids=edits[key]
        assert len(ids)==len(set(ids))==int(case["gold"])
        assert all(attrs[i]>=4 for i in ids)
        for subset in ("all","outside"):
            loc=[i for i in ids if subset=="all" or attrs[i]==4]
            universe=(attrs>=4 if subset=="all" else attrs==4)
            assert all(universe[i] for i in loc)
            for view in ("log","stack_only","both","error"):
                mask=views[view]>0
                observed=sum(bool(mask[i]) for i in loc)
                if subset=="all":
                    assert observed==int(counts[key][view+"_labels"])
                r=dict(issue=key,repo=case["repo"],audited=case["audited"],panel=case["panel"],
                       subset=subset,view=view,labels=len(loc),identified=observed,hit=int(observed>0),
                       pool=int(universe.sum()),reached=int((mask&universe).sum()))
                for name,groups in (("role",attrs),("matched",steps.astype("i8")*8+attrs)):
                    strata=Counter(groups[i] for i in loc)
                    probabilities=[]
                    for tag,m in strata.items():
                        use=groups==tag
                        assert np.all(universe[use])
                        n=int(use.sum())
                        k=int((mask&use).sum())
                        probabilities.append(expected(n,k,m))
                    chance=1-prod(1-p for p in probabilities)
                    assert 0<=chance<=1
                    if chance in (0,1):
                        assert chance==r["hit"]
                    r[name]=chance
                yield r


def aggregate(rows):
    for group in ("all","audited","primary","no_root_edit"):
        roots={r["issue"] for r in off.table("evaluation/edits") if int(r["role"])}
        for subset in ("all","outside"):
            for view in ("log","stack_only","both","error"):
                sel=[r for r in rows if r["view"]==view and r["subset"]==subset and
                     (group=="all" or (group=="no_root_edit" and r["issue"] not in roots)
                      or (group=="primary" and int(r["panel"])) or (group=="audited" and int(r["audited"])))]
                repos={r["repo"] for r in sel}
                total=fsum(r["hit"]-r["matched"] for r in sel)
                omission=[fsum(r["hit"]-r["matched"] for r in sel if r["repo"]!=p) for p in repos]
                yield dict(group=group,subset=subset,view=view,cases=len(sel),projects=len(repos),
                           eligible=sum(r["labels"]>0 for r in sel),labels=sum(r["labels"] for r in sel),
                           visible=sum(r["identified"] for r in sel),observed=sum(r["hit"] for r in sel),
                           role=fsum(r["role"] for r in sel),matched=fsum(r["matched"] for r in sel),
                           variable=sum(0<r["matched"]<1 for r in sel),excess=total,
                           min_omit=min(omission),max_omit=max(omission),
                           pool=sum(r["pool"] for r in sel),reached=sum(r["reached"] for r in sel))


def save(file,rows):
    with (ROOT/file).open("w") as f:
        writer=csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def run():
    assert __debug__
    rows=list(measurements())
    assert len(rows)==39*2*4
    totals=list(aggregate(rows))
    save("controls.csv",rows)
    save("controls-summary.csv",totals)
    print("verified",len(rows),"observations and",len(totals),"control summaries")


if __name__=="__main__":
    run()
