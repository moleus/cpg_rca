"""Reconcile paired outcomes, exclusions and changed issue IDs without any source text."""
from collections import Counter, defaultdict
import csv
from hashlib import sha256
from pathlib import Path
import math
import sys

ROOT=Path("whole/results")
FITS=("difficult","structure","flow","all_reports","placebo")


def table(p):
    with p.open() as f:
        return list(csv.DictReader(f))


def indexed(rows):
    result={r["issue"]:r for r in rows}
    assert len(result)==len(rows)
    return result


def save(path,rows):
    data=[{k:str(v) for k,v in r.items()} for r in rows]
    if path.exists():
        assert table(path)==data,path
    else:
        with path.open("x") as f:
            w=csv.DictWriter(f,fieldnames=data[0],lineterminator="\n")
            w.writeheader()
            w.writerows(data)


def sign(counts):
    ways=Counter({0:1})
    for d in counts.values():
        if d:
            updated=Counter()
            for v,w in ways.items():
                updated[v+d]+=w
                updated[v-d]+=w
            ways=updated
    return sum(v for k,v in ways.items() if abs(k)>=abs(sum(counts.values())))/sum(ways.values())


def training_checks(p,rows):
    repos={r["repo"] for r in rows}
    assert len(repos)==46
    assert sum(r["group"]!="near" for r in rows)==145
    assert sum(r["group"]!="near" and r["overlap"]=="disjoint" for r in rows)==101
    fits=table(p/"coefficients.csv")
    assert len(fits)==235
    assert {(r["repo"],r["arm"]) for r in fits}=={(k,v) for k in repos|{"external"} for v in FITS}
    for model in fits:
        group=[r for r in rows if r["repo"]!=model["repo"] and
               (model["arm"]=="all_reports" or r["group"]!="near")]
        keys=sorted(r["issue"] for r in group)
        assert sha256("\n".join(keys).encode()).hexdigest()==model["training"]
        assert len(keys)==int(model["reports"]) and len({r["repo"] for r in group})==int(model["projects"])
        assert all(math.isfinite(float(x)) for x in list(model.values())[5:])
    return repos


def controls(stage):
    transfer=stage=="fit-transfer20"
    path=ROOT/stage
    rows=table(path/"paired.csv")
    cases=indexed(rows)
    receipts=indexed(table(path/"receipts.csv"))
    assert cases.keys()==receipts.keys() and len(cases)==(39 if transfer else 228)
    assert sum(int(r["pool"]) for r in receipts.values())==(1556961 if transfer else 3159772)
    base,distant=("registered","distant") if transfer else ("base","remote")
    arms=(base,distant,*FITS)
    groups={"all":rows}
    if transfer:
        arms+=("type_registered","type_distant","type_placebo")
        refs=indexed(table(ROOT/"twentieth/evaluation/cases.csv"))
        old=table(ROOT/"distant-fit/paired.csv")
        assert training_checks(ROOT/"distant-fit",old).isdisjoint(r["repo"] for r in rows)
        for k,r in cases.items():
            assert all(refs[k][s]==r[s] for s in ("registered","distant","mapped","repo"))
            assert refs[k]["panel"]==r["primary_difficult"]
        for col in ("separate","primary_difficult","rootless"):
            groups[col]=[r for r in rows if int(r[col])]
        groups["separate_rootless"]=[r for r in groups["separate"] if int(r["rootless"])]
        groups["type"]=[r for r in rows if int(r["promoted"])]
        assert [len(groups[g]) for g in ("separate","rootless","primary_difficult")]==[28,17,3]
    else:
        training_checks(path,rows)
        for r in rows:
            groups.setdefault(r["group"],[]).append(r)
            if r["group"]!="near":
                for g in ("difficult","difficult_"+r["overlap"],"family_"+r["family"]):
                    groups.setdefault(g,[]).append(r)
    edits=defaultdict(list)
    for r in table(path/"edits.csv"):
        k=r["issue"]
        assert all(1<=int(r[arm])<=int(receipts[k]["pool"]) for arm in arms)
        edits[k].append(r)
    assert sum(map(len,edits.values()))==(111 if transfer else 1027)
    assert set(edits)<=cases.keys()
    for k,r in cases.items():
        assert len(edits[k])==len({x["id"] for x in edits[k]})
        assert all(min((int(x[a]) for x in edits[k]),default=0)==int(r[a]) for a in arms)
    summary=table(path/"summary.csv")
    prior={(r["group"],r["arm"]):r for r in summary}
    assert len(prior)==len(summary)==len(groups)*len(arms)
    changes=[]
    contrasts=[]
    def hit(r,a):
        return int(0<int(r[a])<=10)
    for ref in (distant,base):
        for arm in arms:
            for g,part in groups.items():
                a=b=gain=loss=0
                blocks=Counter()
                for r in part:
                    x,y=hit(r,ref),hit(r,arm)
                    a+=x
                    b+=y
                    gain+=y>x
                    loss+=x>y
                    blocks[r["repo"]]+=y-x
                    if g=="all" and x!=y:
                        changes.append(dict(reference=ref,arm=arm,issue=r["issue"],repo=r["repo"],
                                            before=r[ref],after=r[arm],change="gain" if y>x else "loss"))
                assert b-a==gain-loss==sum(blocks.values())
                if ref==distant:
                    q=prior[g,arm]
                    assert [int(q[c]) for c in ("n" if transfer else "reports","projects","top10","gains","losses")]==[
                        len(part),len(blocks),b,gain,loss]
                leave=[100*(b-a-d)/sum(r["repo"]!=repo for r in part) for repo,d in blocks.items() if len(blocks)>1]
                contrasts.append(dict(group=g,reference=ref,arm=arm,n=len(part),projects=len(blocks),top10_ref=a,top10=b,
                                      gains=gain,losses=loss,delta_pp=100*(b-a)/len(part) if part else "",
                                      changed_projects=sum(bool(v) for v in blocks.values()),
                                      p_sign=sign(blocks) if leave else "",
                                      leave_min=min(leave,default=""),leave_max=max(leave,default="")))
    save(path/"changes.csv",changes)
    save(path/"comparisons.csv",contrasts)
    print(stage,len(cases),"cases",len(contrasts),"contrasts",len(changes),"changes across both references")


if __name__=="__main__":
    assert __debug__ and sys.argv[1:] in (["distant-fit"],["fit-transfer20"])
    controls(sys.argv[1])
