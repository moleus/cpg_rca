"""Reconstruct the direct-edit endpoint from the public vectors, strata and masks."""
from collections import Counter, defaultdict
from math import comb
from pathlib import Path
import numpy as np
from whole.fit_audit import indexed, save, sign, table
from whole.order21 import OUT, ORDERS, arrays

E=OUT/"evaluation"


def flag(r,k):
    assert r[k] in ("0","1"),(k,r[k])
    return int(r[k])


def hit(r,name):
    return int(1<=int(r[name])<=10)


def compare(group,rows,name):
    by_repo=Counter()
    lost=gained=base=0
    for r in rows:
        a,b=hit(r,"registered"),hit(r,name)
        base+=a
        lost+=a>b
        gained+=a<b
        by_repo[r["repo"]]+=b-a
    return dict(group=group,model=name,n=len(rows),projects=len(by_repo),base=base,
                alternative=base-lost+gained,lost=lost,gained=gained,
                p_project=sign(by_repo) if len(by_repo)>1 else "",
                need=(4*len(rows)+4)//5 if rows else "",
                unmapped=sum(int(r["mapped"])==0 for r in rows),
                enclosing_included=sum(hit(r,"old_"+name) for r in rows))


def verify(rows,summary):
    d=compare(summary["group"],rows,summary["model"])
    for key,v in d.items():
        assert str(v)==summary[key],(key,v,summary)
    passed=int(d["alternative"]>=d["need"]) if rows and d["group"]=="primary" and d["model"]=="state" else ""
    assert str(passed)==summary["pass80"]


def check():
    cases=indexed(table(E/"cases.csv"))
    quality=indexed(table(OUT/"quality.csv"))
    masks=indexed(table(OUT/"masks.csv"))
    overlap=indexed(table(Path("results/twentyfirst-overlap.csv")))
    families={r["repo"]:r for r in table(Path("results/twentyfirst-families.csv"))}
    assert len(cases)==178 and cases.keys()==quality.keys()==masks.keys()==overlap.keys()
    edits=defaultdict(dict)
    for r in table(E/"edits.csv"):
        i=int(r["id"])
        items=edits[r["issue"]]
        assert i>0 and i not in items
        items[i]=r
    assert sum(map(len,edits.values()))==549
    seen=set()
    for k,d,ranks in arrays():
        c=cases[k]
        seen.add(k)
        assert len(edits[k])==int(c["mapped"])==int(c["gold"])==int(c["declared_targets"])
        assert len(ranks["registered"])==int(c["pool"])
        for i,r in edits[k].items():
            assert i<=d.shape[1]
            assert d[:,i-1].tolist()==[int(r["deep_bothcall"]),int(r["deep_receiver"])]
        for field in ("deep_bothcall","deep_receiver"):
            a=min((int(r[field]) for r in edits[k].values() if int(r[field])>0),default=-1)
            assert a==int(c[field])
        for name,v in ranks.items():
            for i,r in edits[k].items():
                assert int(r[name])==v[i-1]
            best=min((int(v[i-1]) for i in edits[k]),default=0)
            assert best==int(c[name])
            assert int((v<best).sum())==int(c[name+"_ahead"])
            assert int((v==best).sum())==int(c[name+"_ties"])
            assert flag(c,name+"_hit")==hit(c,name)
        f=families[c["repo"]]
        for x in ("clean","strict","frame_gold","primary","unique","gold"):
            assert c[x]==masks[k][x]
        assert c["audited"]==f["audited_separate"] and c["non_commons"]==f["non_commons"]
        strict=c["scope"]=="remote" and flag(c,"clean") and flag(c,"strict") and not flag(c,"frame_gold")
        assert int(strict)==flag(c,"primary")
        dist=int(c["deep_bothcall"])
        assert c["distance"]==("no_path" if dist<0 else "near" if dist<=2 else "far")
        hard=strict and dist not in (1,2)
        duplicate=any(overlap[k]["within_"+x] for x in ("raw","words","source"))
        assert int(strict and not duplicate)==flag(c,"unique")
        assert int(hard)==flag(c,"difficulty")
        eligible=hard and flag(c,"audited")
        assert int(eligible)==flag(c,"including_repeats")
        assert int(eligible and not duplicate)==flag(c,"panel")
    assert seen==cases.keys()==edits.keys()
    paths=table(OUT/"variable-census/paths.csv")
    assert len(paths)==2196
    witnesses=set()
    for p in paths:
        k,i,view,mode=p["issue"],int(p["id"]),p["view"],p["mode"]
        e=edits[k][i]
        assert mode in ("receiver","values") and view in ("prior","all")
        assert p["matches"]=="1"
        witnesses.add((k,i,view,mode))
        assert len(p["transfers"].split())==max(0,int(p["steps"]))
        if mode=="receiver" and view=="all":
            dep=int(e["deep_receiver"])
            assert int(p["steps"])==(dep if dep<=24 else -1)
    assert len(witnesses)==len(paths)
    rows=list(cases.values())
    sub=lambda field:[r for r in rows if flag(r,field)]
    main=sub("panel")
    groups=dict(primary=main,all=rows,including_repeats=sub("including_repeats"),
        repeated=[r for r in sub("including_repeats") if not flag(r,"unique")],
        strict_all=sub("primary"),strict_audited=[r for r in sub("primary") if flag(r,"audited")],
        without_commons=[r for r in main if flag(r,"non_commons")],
        outside=[r for r in main if flag(r,"outside")],
        all_audited=sub("audited"),original_separate=sub("separate"),old_mask=sub("old_panel"),
        related=[r for r in rows if not flag(r,"audited")],
        related_difficult=[r for r in sub("difficulty") if not flag(r,"audited")],
        original_difficult=[r for r in sub("difficulty") if flag(r,"separate")],
        far=[r for r in main if r["distance"]=="far"],no_path=[r for r in main if r["distance"]=="no_path"])
    summary=table(E/"summary.csv")
    assert {(s["group"],s["model"]) for s in summary}=={(g,n) for g in groups for n in ORDERS}
    for s in summary:
        verify(groups[s["group"]],s)
    projects=table(E/"projects.csv")
    assert len(projects)==31*3*7
    for s in projects:
        verify([r for r in groups[s["group"]] if r["repo"]==s["repo"]],s)
    extra=[]
    def measure(name,part):
        random=sum(1-comb(int(c["pool"])-int(c["gold"]),10)/comb(int(c["pool"]),10) for c in part)
        full=sum(flag(c,"full_path") for c in part)
        long=sum(int(c["deep_receiver"])>24 for c in part)
        roots=sum(flag(c,"full_root") for c in part)
        for key in ORDERS:
            extra.append(dict(**compare(name,part,key),roots=roots,short_path=full,long_only=long,
                              random_hits=f"{random:.8f}",
                              hit_without_root=sum(hit(c,key) and not flag(c,"full_root") for c in part),
                              hit_without_path=sum(hit(c,key) and int(c["deep_receiver"])<0 for c in part)))
    for g,part in groups.items():
        measure(g,part)
    for frame in (0,1):
        for size in ("one","two","three_plus"):
            def keep(c):
                q=quality[c["issue"]]
                return (int(q["frame_records"])>0)==frame and min(3,int(q["accepted"]))==("one","two","three_plus").index(size)+1
            measure(f"frames{frame}_{size}",[c for c in rows if keep(c)])
    for field in ("zero_root","frame_gold","full_root","full_path"):
        measure("with_"+field,sub(field))
        measure("without_"+field,[c for c in rows if not flag(c,field)])
    save(E/"strata.csv",extra)
    print("verified",len(seen),"cases",len(paths),"paths or absences",len(summary),"summaries",len(projects),"project results")
    print(extra[6])


if __name__=="__main__":
    assert __debug__
    check()
