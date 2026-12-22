"""Audit seven fixed retrospective rankings from anonymous receipts and per-edit ranks."""
from collections import Counter, defaultdict
from hashlib import sha256
import lzma
from math import fsum
from pathlib import Path
import sys
import numpy as np
from whole import order20
from whole.fit_audit import ROOT,table,indexed,save,sign

OUT=ROOT/"state-replay"
ARMS=("registered","distant","soft","qualified","writers","shifted","state")
WAVES="ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth".split()
RECENT="twentieth"
COMPARISONS=[("registered",arm) for arm in ARMS[1:]]+[
    ("soft","qualified"),("soft","writers"),("soft","state"),("qualified","state"),
    ("writers","state"),("shifted","state"),("qualified","shifted"),("distant","state")]


def recent_orders(receipts):
    old=indexed(table(ROOT/"fit-transfer20/receipts.csv"))
    with lzma.open(order20.OUT,"rb") as f:
        for a,b in order20.records():
            k=a["issue"]
            n=int(a["pool"])
            assert a["candidate_order"]==receipts[k]["order"]==old[k]["order"]
            assert len(f.read(9*n))==9*n
            for r in (a,b):
                name=r["model"]
                raw=f.read(4*n)
                assert len(raw)==4*n and sha256(raw).hexdigest()==receipts[k][name]
                wider=np.frombuffer(raw,"<i4").astype("<i8")
                assert sha256(wider.tobytes()).hexdigest()==old[k][name]==r["worst"]
        assert not f.read(1)


def audit(wave):
    recent=wave==RECENT
    path=ROOT/("fit-transfer20" if recent else "distant-fit")
    old=indexed(table(path/"paired.csv"))
    previous=indexed(table(path/"receipts.csv"))
    inv=indexed(table(ROOT/("twentieth/source-content.csv" if recent else "pm-transfer/inventory.csv")))
    refs=indexed(table(OUT/(wave+"-receipts.csv")))
    cases=indexed(table(OUT/(wave+"-paired.csv")))
    collision=indexed(table(OUT/(wave+"-ifabsent.csv")))
    assert cases.keys()==refs.keys()==collision.keys()=={k for k,r in inv.items() if recent or r["wave"]==wave}
    if recent:
        recent_orders(refs)
    edits=defaultdict(list)
    by_id={(r["issue"],r["id"]):r for r in table(path/"edits.csv") if r["issue"] in cases}
    for r in table(OUT/(wave+"-edits.csv")):
        k=r["issue"]
        ref=by_id.pop((k,r["id"]))
        assert 1<=int(r["id"])<=int(refs[k]["pool"])
        assert r["registered"]==ref["registered" if recent else "base"]
        assert r["distant"]==ref["distant" if recent else "remote"]
        assert int(r["typed"]) in (0,1) and int(r["witnesses"])>=0 and int(r["credit"])>=0
        assert int(r["witnesses"]) or int(r["credit"])==0
        assert all(1<=int(r[arm])<=int(refs[k]["pool"]) for arm in ARMS)
        edits[k].append(r)
    assert not by_id
    for k,r in cases.items():
        ref=refs[k]
        prior=old[k]
        assert ref["wave"]==wave and ref["repo"]==prior["repo"]==r["repo"]
        assert ref["manifest"]==inv[k]["manifest"] and ref["pool"]==previous[k]["pool"]
        assert ref["files"]==inv[k]["paths" if recent else "files"]
        assert all(len(bytes.fromhex(ref[x]))==32 for x in (*ARMS,"support","order","manifest"))
        if recent:
            assert ref["typed"]==previous[k]["promoted"]
            assert int(r["group"]=="difficult")==int(prior["primary_difficult"])
            assert r["separate"]==prior["separate"]
        else:
            assert ref["registered"]==previous[k]["base"] and ref["distant"]==previous[k]["remote"]
            assert ref["order"]==inv[k]["order"]
            assert r["group"]==prior["group"] and int(r["separate"])==int(prior["overlap"]=="disjoint")
        assert int(r["labels"])==len(edits[k])
        assert int(r["typed"])==sum(int(e["typed"]) for e in edits[k])
        assert int(r["writer_count"])==sum(int(e["credit"])>0 for e in edits[k])
        for a in ARMS:
            assert int(r[a])==min((int(e[a]) for e in edits[k]),default=0)
        yield dict(**r,wave=wave,category=prior["scope" if recent else "family"],files=int(ref["files"]),pool=int(ref["pool"]),
                   invalid=int(ref["invalid"]),promoted=int(ref["typed"]),credited=int(ref["writer_count"]),
                   witnesses=int(ref["witnesses"]),readersIfAbsent=int(collision[k]["readers"]),
                   writersIfAbsent=int(collision[k]["writers"]),hasPairs=int(any(int(e["witnesses"]) for e in edits[k])))


def cohorts(stage,rows):
    groups={"all":rows,"separate":[r for r in rows if int(r["separate"])],
            "difficult":[r for r in rows if r["group"] in ("difficult","distant","unreached")]}
    groups["separate_difficult"]=[r for r in groups["difficult"] if int(r["separate"])]
    if stage=="historical":
        for name in ("near","distant","unreached"):
            groups[name]=[r for r in rows if r["group"]==name]
    assert [len(rows),len(groups["difficult"]),len(groups["separate_difficult"]),
            sum(r["pool"] for r in rows),sum(int(r["labels"]) for r in rows)]==(
                [228,145,101,3159772,1027] if stage=="historical" else [39,3,3,1556961,111])
    return groups


def hit(r,a,n=10):
    return int(0<int(r[a])<=n)


def compare(stage,groups):
    summaries={(r["group"],r["model"]):r for r in table(OUT/(stage+"-summary.csv"))}
    for group,rows in groups.items():
        for arm in ARMS:
            entry=summaries.pop((group,arm))
            assert int(entry["n"])==len(rows) and int(entry["top10"])==sum(hit(r,arm) for r in rows)
            assert int(entry["gains"])==sum(hit(r,arm)>hit(r,"registered") for r in rows)
            assert int(entry["losses"])==sum(hit(r,arm)<hit(r,"registered") for r in rows)
        for ref,arm in COMPARISONS:
            diff=Counter()
            for r in rows:
                diff[r["repo"]]+=hit(r,arm)-hit(r,ref)
            net=sum(diff.values())
            omit=[net-d for d in diff.values()]
            yield dict(panel=stage,group=group,reference=ref,model=arm,reports=len(rows),projects=len(diff),
                       before=sum(hit(r,ref) for r in rows),after=sum(hit(r,arm) for r in rows),
                       gains=sum(hit(r,arm)>hit(r,ref) for r in rows),
                       losses=sum(hit(r,arm)<hit(r,ref) for r in rows),net=net,
                       left_min=min(omit),left_max=max(omit),p_project=sign(diff),
                       improved_rank=sum(0<int(r[arm])<int(r[ref]) for r in rows),
                       worsened_rank=sum(0<int(r[ref])<int(r[arm]) for r in rows))
    assert not summaries


def metrics(stage,group,rows):
    counts=("files","pool","invalid","promoted","credited","witnesses","labels","typed",
            "writer_count","hasPairs","readersIfAbsent","writersIfAbsent")
    return dict(panel=stage,group=group,reports=len(rows),projects=len({r["repo"] for r in rows}),
                no_labels=sum(not int(r["labels"]) for r in rows),
                typed_reports=sum(int(r["typed"])>0 for r in rows),
                credited_reports=sum(int(r["writer_count"])>0 for r in rows),
                ifabsent_overlap=sum(bool(r["readersIfAbsent"] and r["writersIfAbsent"]) for r in rows),
                **{k:sum(int(r[k]) for r in rows) for k in counts})


def outcomes(stage,rows):
    for r in rows:
        result={}
        for arm in ARMS:
            rank=int(r[arm])
            assert bool(rank)==bool(int(r["labels"]))
            result[arm]=("unmapped" if rank==0 else "hit" if rank<=10 else "11-30" if rank<=30 else "31+")
        yield dict(panel=stage,wave=r["wave"],issue=r["issue"],repo=r["repo"],category=r["category"],
                   group=r["group"],labels=r["labels"],with_credit=r["writer_count"],with_type=r["typed"],**result)


def categories(stage,rows):
    for group in ("all","difficult"):
        subset=rows if group=="all" else [r for r in rows if r["group"] in ("difficult","distant","unreached")]
        for cat in sorted({r["category"] for r in subset}):
            part=[r for r in subset if r["category"]==cat]
            for arm in ARMS:
                yield dict(panel=stage,group=group,category=cat,model=arm,reports=len(part),
                           projects=len({r["repo"] for r in part}),top10=sum(hit(r,arm) for r in part),
                           gains=sum(hit(r,arm)>hit(r,"registered") for r in part),
                           losses=sum(hit(r,arm)<hit(r,"registered") for r in part),
                           writer_coverage=sum(int(r["writer_count"])>0 for r in part),
                           type_coverage=sum(int(r["typed"])>0 for r in part))


def main(selection):
    assert __debug__ and set(selection)<=set(WAVES+[RECENT])
    cases={}
    for w in selection or [*WAVES,RECENT]:
        rows=list(audit(w))
        cases[w]=rows
        print(w,len(rows),"cases",sum(r["pool"] for r in rows),"candidates",sum(r["invalid"] for r in rows),"invalid")
    if selection:
        return
    changes,summary,counts,comparisons,classified,factors=[],[],[],[],[],[]
    for stage,keys in (("historical",WAVES),("recent",[RECENT])):
        items=[r for w in keys for r in cases[w]]
        assert len(indexed(items))==len(items)
        classified.extend(outcomes(stage,items))
        factors.extend(categories(stage,items))
        groups=cohorts(stage,items)
        comparisons.extend(compare(stage,groups))
        for name,rows in list(groups.items())+[(w,cases[w]) for w in keys]:
            counts.append(metrics(stage,name,rows))
            for a in ARMS:
                summary.append(dict(panel=stage,group=name,model=a,n=len(rows),
                            **{"top"+str(q):sum(hit(r,a,q) for r in rows) for q in (1,3,10,30)},
                            mrr30=fsum(1/int(r[a]) for r in rows if hit(r,a,30))/len(rows)))
        for r in items:
            for ref,arm in COMPARISONS:
                d=hit(r,arm)-hit(r,ref)
                if d:
                    changes.append(dict(panel=stage,wave=r["wave"],group=r["group"],separate=r["separate"],
                        issue=r["issue"],reference=ref,model=arm,before=r[ref],after=r[arm],
                        change="gain" if d>0 else "loss",labels=r["labels"],typed=r["typed"],credited=r["writer_count"]))
    for name,rows in (("outcomes",classified),("categories",factors),("comparisons",comparisons),("changes",changes),("coverage",counts),("metrics",summary)):
        save(OUT/(name+".csv"),rows)
    print("verified",len(comparisons),"comparisons and",len(changes),"changes")


if __name__=="__main__":
    main(sys.argv[1:])
