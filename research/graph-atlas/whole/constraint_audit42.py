"""Audit published vectors, before/after ranks and optimistic ceilings without fitting."""
from collections import Counter,defaultdict
from hashlib import sha256
import lzma
from pathlib import Path
import sys
import numpy as np
from whole.fit_audit import ROOT,table,indexed,save,sign

OUT=ROOT/"constraints42"
PRIOR=ROOT/"state-replay"
WAVES="ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth twentieth".split()
BASES=("registered","distant")
ARMS=("contract","rotated","priority")
NAMES=(*BASES,*(b+"_"+a for b in BASES for a in ARMS))
RULES="arguments buffer comparator numeric property type uri".split()


def digest(raw):
    return sha256(raw).hexdigest()


def reconstruct(base,marks,rotated):
    # Independent ordinal calculation. The preferred group has the lowest cost.
    assert sorted(set(np.unique(marks)))==sorted(set(np.unique(rotated)))
    assert np.array_equal(np.bincount(marks),np.bincount(rotated))
    def rank(cost):
        return np.searchsorted(np.sort(cost),cost,side="right").astype("<i4")
    assert np.array_equal(rank(base),base)
    assert 0<=marks.min()<=marks.max()<=4
    results={"contract":rank((base+5)/np.exp2(marks.astype(float))),
             "rotated":rank((base+5)/np.exp2(rotated.astype(float))),
             "priority":rank(base-(len(base)+1)*marks.astype(np.int64))}
    return results


def ideal(base,idx,marks):
    # Grant a bonus to exactly one correct edit. All other methods keep baseline.
    if not len(idx):
        return 0
    before=base.astype(np.int64)+5
    def pos(i):
        # Exclude the selected edit's own unmodified score, then count its new score once.
        return int(np.count_nonzero(before*(2**int(marks[i]))<=before[i]))+int(marks[i]>0)
    return min(map(pos,idx))


def audit(wave):
    ref=indexed(table(PRIOR/(wave+"-receipts.csv")))
    previous=indexed(table(PRIOR/(wave+"-paired.csv")))
    labels={(r["issue"],r["id"]):r for r in table(PRIOR/(wave+"-edits.csv"))}
    pairs=indexed(table(OUT/(wave+"-paired.csv")))
    checks=indexed(table(OUT/(wave+"-receipts.csv")))
    probes=indexed([r for r in table(Path("results/constraints42.csv")) if r["wave"]==wave])
    assert checks.keys()==ref.keys()==previous.keys()==pairs.keys()==probes.keys()
    entries=defaultdict(list)
    for r in table(OUT/(wave+"-edits.csv")):
        old=labels.pop((r["issue"],r["id"]))
        assert all(r[a]==old[a] for a in BASES)
        entries[r["issue"]].append(r)
    assert not labels
    vecfile=OUT/(wave+"-active.xz")
    raw=lzma.decompress(vecfile.read_bytes()) if vecfile.exists() else b""
    offset=0
    for k,r in checks.items():
        c=pairs[k]
        assert all(r[a]==ref[k][a] for a in ("wave","repo","manifest","order","pool","files",*BASES))
        assert all(c[a]==previous[k][a] for a in ("repo","group","separate","labels",*BASES))
        assert c["rules"]==r["rules"]=="+".join(t for t in RULES if int(probes[k][t]))
        assert all(len(bytes.fromhex(r[a]))==32 for a in (*NAMES,"signal","control","manifest","order"))
        n=int(c["candidates"])
        assert n==int(r["pool"]) and c["marked"]==r["marked"] and len(entries[k])==int(c["labels"])
        assert 0<=int(r["strong"])<=int(r["marked"])<=int(r["scanned"])<=n-int(r["invalid"])
        idx=np.array([int(t["id"])-1 for t in entries[k]],dtype=np.int64)
        assert np.all((idx>=0)&(idx<n))
        assert int(c["labeled"])==sum(int(t["strength"])>0 for t in entries[k])
        assert int(c["strongest"])==max((int(t["strength"]) for t in entries[k]),default=0)
        for name in NAMES:
            assert int(c[name])==min((int(t[name]) for t in entries[k]),default=0)
            assert all(1<=int(t[name])<=n for t in entries[k])
        x=dict(c,scanned=r["scanned"],invalid=r["invalid"],strong=r["strong"],files=r["files"])
        if not r["rules"]:
            assert r["scanned"]==r["invalid"]=="0"
            assert r["signal"]==r["control"]==digest(bytes(n))
            assert all(t["strength"]==t["placebo"]=="0" for t in entries[k])
            for b in BASES:
                assert all(x1[b+"_"+a]==x1[b] for x1 in [r,c,*entries[k]] for a in ARMS)
                x[b+"_perfect_precision"]=x[b+"_maximum"]=int(c[b])
        else:
            assert len(raw)>=offset+10*n
            bases=np.frombuffer(raw,dtype="<i4",count=2*n,offset=offset).reshape(2,n)
            marks,rot=np.frombuffer(raw,dtype="i1",count=2*n,offset=offset+8*n).reshape(2,n)
            offset+=10*n
            assert digest(marks)==r["signal"] and digest(rot)==r["control"]
            assert (marks>0).sum()==int(r["marked"]) and (marks>=3).sum()==int(r["strong"])
            for i,t in zip(idx,entries[k],strict=True):
                assert marks[i]==int(t["strength"]) and rot[i]==int(t["placebo"])
            for b,base in zip(BASES,bases,strict=True):
                assert digest(base)==r[b]
                for a,v in {"":base,**reconstruct(base,marks,rot)}.items():
                    name=b+"_"+a if a else b
                    assert digest(v)==r[name]
                    assert [int(t[name]) for t in entries[k]]==v[idx].tolist()
                actual=int(c[b+"_contract"])
                upper=ideal(base,idx,marks)
                limit=ideal(base,idx,np.full(n,4,dtype=np.int8))
                assert 0<=limit<=upper<=actual and upper<=int(c[b])
                x[b+"_perfect_precision"]=upper
                x[b+"_maximum"]=limit
        yield x
    assert len(raw)==offset


def hit(r,k):
    return int(0<int(r[k])<=10)


def compare(stage,group,rows,ref,name):
    deltas=Counter()
    for r in rows:
        deltas[r["repo"]]+=hit(r,name)-hit(r,ref)
    gain=sum(hit(r,name)>hit(r,ref) for r in rows)
    lost=sum(hit(r,name)<hit(r,ref) for r in rows)
    net=sum(deltas.values())
    assert net==gain-lost
    leave=[net-x for x in deltas.values()] if len(deltas)>1 else []
    return dict(panel=stage,group=group,reference=ref,model=name,n=len(rows),projects=len(deltas),
        triggered=sum(bool(r["rules"]) for r in rows),before=sum(hit(r,ref) for r in rows),
        after=sum(hit(r,name) for r in rows),gain=gain,loss=lost,net=net,
        rank_up=sum(int(r[name])<int(r[ref]) for r in rows),
        rank_down=sum(int(r[name])>int(r[ref]) for r in rows),
        p_project=sign(deltas) if len(deltas)>1 else "",
        omit_min=min(leave,default=""),omit_max=max(leave,default=""))


def groups(history,rows):
    difficult=[r for r in rows if r["group"] in ("difficult","distant","unreached")]
    separate=[r for r in difficult if int(r["separate"])]
    result={"difficult":difficult,"disjoint_difficult":separate,"all":rows,
            "disjoint":[r for r in rows if int(r["separate"])]}
    if history:
        for name in ("near","distant","unreached"):
            result[name]=[r for r in rows if r["group"]==name]
    for key in ("difficult","disjoint_difficult","all"):
        result[key+"_active"]=[r for r in result[key] if r["rules"]]
    return result


def main():
    if len(sys.argv)>1:
        for wave in sys.argv[1:]:
            assert wave in WAVES
            rows=list(audit(wave))
            print(wave,len(rows),sum(int(r["labels"]) for r in rows))
        return
    allrows=[r for w in WAVES for r in audit(w)]
    assert len(indexed(allrows))==267
    assert sum(int(r["labels"]) for r in allrows)==1138
    triggered=[r for r in allrows if r["rules"]]
    assert len(triggered)==21
    changes=[]
    contrasts=[]
    ceilings=[]
    for history in (True,False):
        stage="history" if history else "twentieth"
        rows=[r for r in allrows if (r["wave"]!="twentieth")==history]
        parts=groups(history,rows)
        assert [len(parts[k]) for k in ("all","difficult","disjoint_difficult","all_active")]==(
            [228,145,101,20] if history else [39,3,3,1])
        assert sum(int(r["candidates"]) for r in rows)==(3159772 if history else 1556961)
        if history:
            assert len(parts["difficult_active"])==15 and len(parts["disjoint_difficult_active"])==9
        for group,part in parts.items():
            for b in BASES:
                for a in ARMS:
                    contrasts.append(compare(stage,group,part,b,b+"_"+a))
                for other in ("rotated","priority"):
                    contrasts.append(compare(stage,group,part,b+"_"+other,b+"_contract"))
                ceilings.append(dict(panel=stage,group=group,reference=b,n=len(part),
                    active=sum(bool(r["rules"]) for r in part),labeled=sum(int(r["labeled"])>0 for r in part),
                    initial=sum(hit(r,b) for r in part),actual=sum(hit(r,b+"_contract") for r in part),
                    perfect_precision=sum(hit(r,b+"_perfect_precision") for r in part),
                    maximum=sum(hit(r,b+"_maximum") for r in part),
                    active_all_successful=sum(bool(r["rules"]) or hit(r,b) for r in part)))
        for r in rows:
            for b in BASES:
                for a in ARMS:
                    tag=b+"_"+a
                    if hit(r,b)!=hit(r,tag):
                        changes.append(dict(panel=stage,issue=r["issue"],repo=r["repo"],group=r["group"],
                            separate=r["separate"],reference=b,arm=a,before=r[b],after=r[tag],gain=hit(r,tag)))
    save(OUT/"triggered.csv",triggered)
    save(OUT/"comparisons.csv",contrasts)
    save(OUT/"ceilings.csv",ceilings)
    save(OUT/"changes.csv",changes)
    print("verified",len(allrows),"reports",len(triggered),"active",len(contrasts),"summaries",len(changes),"changes")


if __name__=="__main__":
    assert __debug__
    main()
