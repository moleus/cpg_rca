"""Audit every supported depth limit without selecting one for prediction.

Keep the production methods outside the original matched frame/log methods.
Calculate matched control expectations again with the complementary draw, then
resample whole repositories. Use a single draw plan for every condition.
"""
from collections import Counter,defaultdict
import lzma
from math import fsum,isclose,prod
import numpy as np
from whole import offline20 as off,order20
from whole.path_controls20 import vectors,save

NAMES=("log","both","stack_only","bracket","error")
DEPTHS=range(1,25)


def complement(n,k,m):
    """Probability no overlap when k reachable positions are sampled from n with m edits."""
    assert 0<=m<=n and 0<=k<=n
    # Cancel factorials to avoid computing a huge binomial coefficient for large k.
    if n-m<k:
        return 0.
    return prod((n-k-i)/(n-i) for i in range(m))


def cdf(data):
    assert np.all((data==-1)|((data>=1)&(data<=24)))
    return np.bincount(data[data>0],minlength=25).cumsum()


def observations():
    direct=defaultdict(list)
    for r in off.table("evaluation/edits"):
        if r["role"]=="0" and r["production"]=="1":
            direct[r["issue"]].append(int(r["id"])-1)
    matrices=dict(vectors())
    counts=off.keys("evaluation/cases")
    assert set(matrices)==set(counts)
    with lzma.open(order20.OUT,"rb") as f:
        for record,_ in order20.records():
            key=record["issue"]
            n=int(record["methods"])
            data=f.read(8*n)
            assert order20.sha(data)==record["distances"]
            steps=np.frombuffer(data,"<i4",count=n)
            outside=np.frombuffer(f.read(n),"u1")==4
            assert len(f.read(8*n))==8*n
            ids=direct[key]
            assert all(outside[i] for i in ids)
            target=Counter(int(steps[i]) for i in ids)
            for view in NAMES:
                d=matrices[key][view]
                populations=[]
                for step,m in sorted(target.items()):
                    arr=d[outside&(steps==step)]
                    populations.append((len(arr),cdf(arr),m))
                truth=cdf(d[ids])
                size=cdf(d[outside])
                for cap in DEPTHS:
                    p=1-prod(complement(a,int(b[cap]),m) for a,b,m in populations)
                    yield dict(issue=key,repo=counts[key]["repo"],view=view,cap=cap,hit=int(truth[cap]>0),
                               labels=int(truth[cap]),reached=int(size[cap]),matched=p)
        assert not f.read(1)


def paired_band(rows,field,draws,repos,max_error):
    """Percentiles of report-weighted differences after drawing 16 projects."""
    counts=Counter(r["repo"] for r in rows)
    sums=np.array([fsum(field(r) for r in rows if r["repo"]==p) for p in repos])
    assert len(counts)==len(repos)==16 and sum(counts.values())==39
    denominator=np.array([counts[p] for p in repos])[draws].sum(axis=1)
    values=100*sums[draws].sum(axis=1)/denominator
    center=100*fsum(sums)/39
    # Compare deviations within the same project draw before computing quantiles.
    np.maximum(max_error,np.abs(values-center),out=max_error)
    values.sort()
    leave=[100*(fsum(sums)-x)/(39-counts[p]) for p,x in zip(repos,sums)]
    return center,float(values[500]),float(values[19500]),float(min(leave)),float(max(leave))


def run():
    assert __debug__
    source=list(observations())
    ref={(r["issue"],r["view"]):r for r in off.table("context/controls") if r["subset"]=="outside"}
    assert len(source)==39*len(NAMES)*24
    bykey={}
    for r in source:
        v=r["issue"],r["view"]
        bykey[(*v,r["cap"])]=r
        if r["cap"]==24 and v in ref:
            a=ref[v]
            assert int(a["hit"])==r["hit"] and int(a["reached"])==r["reached"]
            assert int(a["identified"])==r["labels"] and isclose(float(a["matched"]),r["matched"],abs_tol=1e-13)
    assert len(bykey)==len(source)
    repos=sorted({r["repo"] for r in source})
    draws=np.random.default_rng(20261222).integers(0,16,size=(20000,16))
    summary=[]
    max_error=np.zeros(len(draws))
    for view in NAMES:
        for cap in DEPTHS:
            rows=[r for r in source if r["view"]==view and r["cap"]==cap]
            delta,low,high,omit_low,omit_high=paired_band(rows,lambda r:r["hit"]-r["matched"],draws,repos,max_error)
            observed=sum(r["hit"] for r in rows)
            matched=fsum(r["matched"] for r in rows)
            assert isclose(delta,100*(observed-matched)/39,abs_tol=1e-10)
            summary.append(dict(view=view,cap=cap,observed=observed,matched=matched,
                                visible=sum(r["labels"] for r in rows),reached=sum(r["reached"] for r in rows),
                                excess_pp=delta,p025=low,p975=high,min_omit=omit_low,max_omit=omit_high))
    half=float(np.sort(max_error)[19000])
    for r in summary:
        r.update(joint_low=r["excess_pp"]-half,joint_high=r["excess_pp"]+half)
    save("depth-cases.csv",source)
    save("depth-curve.csv",summary)
    print("verified",len(source),"report and depth combinations, 20000 project draws")


if __name__=="__main__":
    run()
