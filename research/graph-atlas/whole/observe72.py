"""Record movements of all candidates around the unchanged branches72 prediction."""
from collections import defaultdict
from pathlib import Path
import sys
import numpy as np

from whole import branches72 as core
from whole.choice import worst
from whole.fit_audit import ROOT, indexed, table, save
from whole.prefix56 import digest


def measure(attrs, deep, info, orders, routes):
    base=orders["distant"]
    n=deep.shape[1]
    prod=attrs[0,:n]==1
    root=info[0][1:]==0
    assert np.array_equal(root,attrs[1,:n]>0)
    eligible=prod & ~root & (attrs[2,:n]<0) & ((deep[0]<0)|(deep[0]>=3))
    allowed=np.flatnonzero(eligible)
    branch=routes["branch"]
    common=dict(methods=n,roots=int(root.sum()),prodRoots=int((prod & root).sum()),
                eligible=len(allowed),pool=len(base),distant=digest(base))
    result={}
    for arm,r in routes.items():
        rank=orders[arm]
        mask=r>0
        assert np.all(eligible[mask[:n]]) and not np.any(mask[n:])
        if arm=="rotated":
            assert np.array_equal(np.sort(r),np.sort(branch))
            assert np.array_equal(r[allowed],np.roll(branch[allowed],len(allowed)//2))
        else:
            assert np.array_equal(mask,branch>0)
        if mask.any():
            assert np.array_equal(r[mask],worst(-r[mask]))
        if not mask.any():
            assert np.array_equal(rank,base)
        before,after=base<=10,rank<=10
        incoming=after & ~before
        outgoing=before & ~after
        assert not np.any(incoming & ~mask)
        assert before.sum()+incoming.sum()==after.sum()+outgoing.sum()
        assert np.array_equal(rank,worst(-rank))
        assert not mask.any() or common["prodRoots"]
        result[arm]=dict(**common,arm=arm,order=digest(rank),route=digest(r),
                         mask=digest(mask),support=int(mask.sum()),routeTop=int(np.sum(mask & (r<=10))),
                         bestRoute=int(np.min(r[mask])) if mask.any() else 0,
                         beforeN=int(before.sum()),afterN=int(after.sum()),
                         up=int(np.sum(rank<base)),down=int(np.sum(rank>base)),
                         entered=int(incoming.sum()),dropped=int(outgoing.sum()),
                         inIDs=" ".join(str(i+1) for i in np.flatnonzero(incoming)),
                         outIDs=" ".join(str(i+1) for i in np.flatnonzero(outgoing)))
    return result


def replay(wave,lab,out):
    if wave=="summary":
        save(out/"summary.csv",list(core.summary(out)))
        return
    original=core.predict
    observed=[]

    def observe(base,attrs,deep,info):
        orders,routes=original(base,attrs,deep,info)
        observed.append(measure(attrs,deep,info,orders,routes))
        return orders,routes

    try:
        core.predict=observe
        core.replay(wave,lab,out)
    finally:
        core.predict=original

    # Join labels only after branches72 has written the proof for this wave.
    proofs=indexed(table(out/f"{wave}-proofs.csv"))
    checks=indexed([r for r in table(ROOT/"turns67/counts"/(wave+".csv")) if r["arm"]=="production"])
    labels=defaultdict(dict)
    for r in table(out/f"{wave}-edits.csv"):
        i=int(r["id"])
        assert i not in labels[r["issue"]]
        labels[r["issue"]][i]=r
    data=[]
    for case,obs in zip(table(out/f"{wave}-reports.csv"),observed,strict=True):
        k=case["issue"]
        p=proofs.pop(k)
        ref=checks.pop(k)
        targets=labels.pop(k,{})
        assert len(targets)==int(case["labels"])
        assert obs["branch"]["entered"]==int(case["entered"])
        for arm,r in obs.items():
            assert r["order"]==p[arm] and r["distant"]==p["distant"] and r["route"]==p[arm+"Route"]
            assert r["pool"]==int(p["pool"]) and r["routeTop"]==int(case[arm+"Top"])
            assert r["support"]==int(case["supported"])==int(ref["marked"])
            marked={i for i,t in targets.items() if int(t[arm+"Route"])>0}
            if arm!="rotated":
                assert r["mask"]==ref["mask"] and marked==set(map(int,ref["markedIDs"].split()))
            incoming=set(map(int,r["inIDs"].split()))
            outgoing=set(map(int,r["outIDs"].split()))
            assert incoming & targets.keys()=={i for i,t in targets.items() if int(t["distant"])>10>=int(t[arm])}
            assert outgoing & targets.keys()=={i for i,t in targets.items() if int(t["distant"])<=10<int(t[arm])}
            data.append(dict(wave=wave,issue=k,**r,markedEdits=len(marked),
                             enteredEdits=len(incoming & targets.keys()),droppedEdits=len(outgoing & targets.keys())))
    assert not labels and not proofs and not checks
    (out/"movements").mkdir(exist_ok=True)
    save(out/"movements"/(wave+".csv"),data)


if __name__=="__main__":
    assert __debug__
    _,name,source,dest=sys.argv
    replay(name,Path(source),Path(dest))
