"""Diagnostic paired control. Reuse identical pseudo-edits across the two input views."""
from collections import Counter,defaultdict
from hashlib import sha256
from math import comb,fsum,isclose
import lzma
import numpy as np
from whole import offline20 as off,order20
from whole.fit_audit import ROOT,save,sign
from whole.path_controls20 import vectors

OUT=ROOT/"context-delta39"
PAIRS=(("log","both"),("stack_only","both"),("error","log"))


def joint(cells):
    """Cells are (N, A, B, union, m) within original role and call-distance strata."""
    den=a=b=neither=1
    for n,u,v,w,m in cells:
        assert 0<m<=n and 0<=max(u,v)<=w<=min(u+v,n)
        den*=comb(n,m)
        a*=comb(n-u,m)
        b*=comb(n-v,m)
        neither*=comb(n-w,m)
    # a and b count draws missing A and B respectively
    return tuple(x/den for x in (neither,a-neither,b-neither,den-a-b+neither))


def distribution(rows):
    pmf={0:1.}
    for r in rows:
        updated=defaultdict(float)
        for k,mass in pmf.items():
            for d,p in ((1,r["p_gain"]),(-1,r["p_loss"]),(0,r["p_same"])):
                updated[k+d]+=p*mass
        pmf=updated
    assert isclose(fsum(pmf.values()),1.)
    return pmf


def cases():
    ids=defaultdict(list)
    ranks={}
    for r in off.table("evaluation/edits"):
        ids[r["issue"]].append(int(r["id"])-1)
        ranks[r["issue"],int(r["id"])-1]=int(r["registered"])
    old={(r["issue"],r["subset"],r["view"]):r for r in off.table("context/controls")}
    roots=off.keys("context/cases")
    assert len(roots)==39 and len(old)==39*2*4
    with lzma.open(order20.OUT,"rb") as f:
        for (meta,_),(key,views) in zip(order20.records(),vectors(),strict=True):
            assert key==meta["issue"]
            n=int(meta["methods"])
            raw=f.read(8*n)
            assert sha256(raw).hexdigest()==meta["distances"]
            steps=np.frombuffer(raw,"<i4").reshape(2,n)[0]
            role=np.frombuffer(f.read(n),"u1")
            assert len(f.read(8*n))==8*n
            groups=steps.astype("i8")*8+role
            seen=roots[key]
            channel=("L" if int(seen["log_root"]) else "")+("S" if int(seen["stack_only_root"]) else "")
            for subset in ("all","outside"):
                edits=[i for i in ids[key] if subset=="all" or role[i]==4]
                strata=[(groups==g,m) for g,m in Counter(groups[i] for i in edits).items()]
                for left,right in PAIRS:
                    a,b=views[left]>0,views[right]>0
                    cells=[(int(use.sum()),int((a&use).sum()),int((b&use).sum()),
                            int(((a|b)&use).sum()),m) for use,m in strata]
                    none,gain,loss,both=joint(cells)
                    observed=[]
                    for v,mask,prob in ((left,a,loss+both),(right,b,gain+both)):
                        ref=old[key,subset,v]
                        hit=int(any(mask[i] for i in edits))
                        assert hit==int(ref["hit"]) and len(edits)==int(ref["labels"])
                        assert isclose(prob,float(ref["matched"]),abs_tol=1e-12)
                        observed.append(hit)
                    added=[i for i in edits if b[i] and not a[i]]
                    yield dict(issue=key,repo=seen["repo"],roots=channel or "none",subset=subset,
                               left=left,right=right,edits=len(edits),before=observed[0],after=observed[1],
                               change=observed[1]-observed[0],added_edits=len(added),
                               added_in_original_top10=sum(0<ranks[key,i]<=10 for i in added),
                               expanded=int((b&~a&(role>=4 if subset=="all" else role==4)).sum()),
                               p_gain=gain,p_loss=loss,p_same=none+both)
        assert not f.read(1)


def summary(rows):
    for subset in ("all","outside"):
        for left,right in PAIRS:
            for channel in ("any","L","S","LS","none"):
                sel=[r for r in rows if r["subset"]==subset and r["left"]==left and r["right"]==right
                     and (channel=="any" or r["roots"]==channel)]
                raw=Counter()
                for r in sel:
                    raw[r["repo"]]+=r["change"]
                obs=sum(raw.values())
                pmf=distribution(sel)
                expected=fsum(r["p_gain"]-r["p_loss"] for r in sel)
                assert isclose(expected,fsum(k*v for k,v in pmf.items()),abs_tol=1e-12)
                tail=fsum(p for d,p in pmf.items() if abs(d-expected)>=abs(obs-expected)-1e-12)
                assert 0<=tail<=1+1e-12
                tail=min(1.,tail)
                omissions=[fsum(r["change"]-r["p_gain"]+r["p_loss"] for r in sel if r["repo"]!=s) for s in raw]
                yield dict(subset=subset,left=left,right=right,roots=channel,n=len(sel),projects=len(raw),
                           eligible=sum(r["edits"]>0 for r in sel),before=sum(r["before"] for r in sel),
                           after=sum(r["after"] for r in sel),net=obs,p_project=sign(raw),
                           expanded=sum(r["expanded"] for r in sel),matched_net=expected,residual=obs-expected,
                           min_omit=min(omissions),max_omit=max(omissions),matched_tail=tail,bonferroni30=min(1.,30*tail))


if __name__=="__main__":
    assert __debug__
    rows=list(cases())
    assert len(rows)==39*2*3
    OUT.mkdir(exist_ok=True)
    save(OUT/"cases.csv",rows)
    save(OUT/"summary.csv",list(summary(rows)))
    print("verified",len(rows),"paired comparisons on 39 fixed reports")
