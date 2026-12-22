"""Independent accounting of candidate burden, path shapes and per-arm supplement bounds."""
from collections import Counter, defaultdict
from pathlib import Path
import math
import re
import sys
from whole.fit_audit import ROOT, indexed, table, save

OLD="ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth".split()
NEW=["twentieth","twentyfirst"]
PRIMARY={"producers66":"producer","turns67":"siblings"}
TYPES=("direct","siblings","shared","multi")


def hit(v):
    return int(0<int(v)<=10)


def block_p(deltas):
    """Two-sided exact sign randomization, flipping all reports in a block together."""
    active=[abs(v) for v in deltas.values() if v]
    if not active:
        return 1.
    distribution=Counter({0:1})
    for v in active:
        nxt=Counter()
        for d,n in distribution.items():
            nxt[d+v]+=n
            nxt[d-v]+=n
        distribution=nxt
    threshold=abs(sum(deltas.values()))
    return sum(n for d,n in distribution.items() if abs(d)>=threshold)/(2**len(active))


def family(repo):
    m=re.match(r"^(maven|commons|directory|myfaces|nifi|servicemix)\d*-",repo)
    if m:
        return m[1]
    if repo in ("httpasyncclient","httpcomponents-client"):
        return "httpcomponents"
    return repo


def kind(seq):
    assert set(seq)<=set("UD")
    changes=sum(a!=b for a,b in zip(seq,seq[1:]))
    if not seq:
        return "none"
    if not changes:
        return "direct"
    if changes==1:
        return "siblings" if seq[0]=="U" else "shared"
    return "multi"


def path_rows(group,keys,edits):
    # The predicate is imposed on the archived first shortest walk; no rerouting.
    reports=defaultdict(set)
    counts=Counter()
    for k in keys:
        for i,r in edits[k].items():
            seq=r["seq"]
            shape=kind(seq)
            ids=list(map(int,r["ids"].split()))
            assert shape==r["shape"]
            assert not ids or (ids[-1]==i and len(ids)==len(seq)+1 and len(ids)==len(set(ids)))
            assert len(seq)==(int(r["call"]) if 0<int(r["call"])<=24 else 0)
            for view in ("original","production"):
                label=shape if view=="original" or int(r["clean"]) else "none"
                reports[view,label].add(k)
                counts[view,label]+=1
    n=sum(len(edits[k]) for k in keys)
    for view in ("original","production"):
        assert sum(counts[view,s] for s in (*TYPES,"none"))==n
        visible=set().union(*(reports[view,s] for s in TYPES))
        for name in (*TYPES,"any","uncovered"):
            if name=="any":
                cases=visible
                methods=n-counts[view,"none"]
            elif name=="uncovered":
                cases=keys-visible
                methods=counts[view,"none"]
            else:
                cases=reports[view,name]
                methods=counts[view,name]
            yield dict(group=group,reports=len(keys),edits=n,view=view,shape=name,
                       withReport=len(cases),methods=methods)


def account(ref,keys,cases,edits,metrics):
    arm=ref["arm"]
    base={k for k in keys if hit(cases[k]["distant"])}
    hits={k for k in keys if hit(cases[k][arm])}
    by_repo=Counter()
    by_family=Counter()
    marked=set()
    sizes=[]
    c=Counter()
    for k in keys:
        a=cases[k]
        entry=metrics[k,arm]
        n=int(entry["marked"])
        assert n==int(a[arm+"N"])
        sizes.append(n)
        ids=set(map(int,entry["markedIDs"].split()))
        assert len(ids)==int(entry["markedEdits"])<=n and ids<=edits[k].keys()
        if arm==PRIMARY[ref["test"]]:
            assert ids=={i for i,r in edits[k].items() if int(r["selected"])}
        if ids:
            marked.add(k)
        delta=hit(a[arm])-hit(a["distant"])
        by_repo[a["repo"]]+=delta
        by_family[family(a["repo"])]+=delta
        for key in ("marked","markedEdits","entered","enteredEdits","dropped","droppedEdits"):
            c[key]+=int(entry[key])
        c["withoutLabels"]+=n*int(not edits[k])
        c["noLabelReports"]+=int(not edits[k])
        c["activeNoLabels"]+=int(n>0 and not edits[k])
        c["active"]+=int(n>0)
        c["targetCount"]+=len(edits[k])
        c["editBefore"]+=sum(hit(r["distant"]) for r in edits[k].values())
        c["editHits"]+=sum(hit(r[arm]) for r in edits[k].values())
    assert hits-base<=marked
    ceiling=len(base|marked)
    checks=dict(reports=len(keys),edits=c["targetCount"],before=len(base),hits=len(hits),
                gained=len(hits-base),lost=len(base-hits),active=c["active"],
                editBefore=c["editBefore"],editHits=c["editHits"],
                editGains=c["enteredEdits"],editLosses=c["droppedEdits"])
    if arm==PRIMARY[ref["test"]]:
        checks.update(ceiling=ceiling,markedEdits=c["markedEdits"],markedReports=len(marked))
    assert all(int(ref[k])==v for k,v in checks.items())
    assert set(ref["gains"].split())==hits-base and set(ref["losses"].split())==base-hits
    assert c["entered"]>=c["enteredEdits"] and c["dropped"]>=c["droppedEdits"]
    clean=sorted(x for x in sizes if x>0)
    return dict(test=ref["test"],panel=ref["panel"],group=ref["group"],arm=arm,
                reports=len(keys),repos=len(by_repo),families=len(by_family),
                edits=c["targetCount"],noLabelReports=c["noLabelReports"],active=c["active"],
                activeNoLabels=c["activeNoLabels"],activeNoMatch=c["active"]-len(marked),
                proposals=c["marked"],matchedEdits=c["markedEdits"],matchedReports=len(marked),
                unmatched=c["marked"]-c["markedEdits"],proposalsNoLabels=c["withoutLabels"],
                activeP50=clean[(len(clean)-1)//2] if clean else "",
                activeP95=clean[math.ceil(0.95*len(clean))-1] if clean else "",
                maximum=max(sizes),addedInTen=c["entered"],addedEdits=c["enteredEdits"],
                addedOther=c["entered"]-c["enteredEdits"],lostEdits=c["droppedEdits"],
                before=len(base),hits=len(hits),gained=len(hits-base),lost=len(base-hits),
                newReach=len(marked-base),ceiling=ceiling,ceilingGap80=max(0,math.ceil(.8*len(keys))-ceiling),
                pRepo=f"{block_p(by_repo):.8g}",pFamily=f"{block_p(by_family):.8g}")


def combined(group,keys,base,marks):
    # A ceiling for the union is an oracle calculation, not another scoring rule.
    before={k for k in keys if hit(base[k])}
    left={k for k in keys if marks[k,"producer"]}
    for arm in ("siblings","production"):
        right={k for k in keys if marks[k,arm]}
        joint=before|left|right
        yield dict(group=group,second=arm,reports=len(keys),before=len(before),
                   producerOnly=len(left-right-before),secondOnly=len(right-left-before),
                   bothOnMiss=len((left & right)-before),
                   bothSameEditOnMiss=sum(bool(marks[k,"producer"] & marks[k,arm]) for k in keys-before),
                   distinctEdits=sum(len(marks[k,"producer"] | marks[k,arm]) for k in keys),
                   ceiling=len(joint),remaining=len(keys-joint))


def main(dest):
    assert __debug__
    ref=table(Path("results/transfers67.csv"))
    missing={r["issue"] for r in table(Path("results/directions67.csv")) if int(r["callOnly"])}
    assert len(missing)==41
    burden=[]
    shapes=[]
    details=defaultdict(dict)
    visibility=[]
    coverage=[]
    baseline={}
    selected={}
    union=[]
    for test,panel in (("producers66","historical"),("producers66","recent"),("turns67","historical")):
        folder=ROOT/test
        waves=OLD if panel=="historical" else NEW
        def data(name):
            return [r for w in waves for r in table(folder/(w+"-"+name+".csv"))]
        cases=indexed(data("reports"))
        proofs=indexed(data("proofs"))
        assert proofs.keys()==cases.keys()
        edits=defaultdict(dict)
        for r in data("edits"):
            k=r["issue"]
            i=int(r["id"])
            assert k in cases and i not in edits[k] and 1<=i<=int(proofs[k]["pool"])
            edits[k][i]=r
        metrics={}
        for w in waves:
            for r in table(folder/"counts"/(w+".csv")):
                k=r["issue"]
                name=r["arm"]
                assert k in cases and cases[k]["wave"]==w and (k,name) not in metrics
                metrics[k,name]=r
        assert len(metrics)==len(cases)*(6 if test=="producers66" else 5)
        for k,r in cases.items():
            assert int(r["labels"])==len(edits[k])
        hard={k for k,r in cases.items() if int(r["difficult"])}
        sep={k for k in hard if int(cases[k]["separate"])}
        groups=dict(all=set(cases),hard=hard,separateHard=sep)
        if panel=="historical":
            assert missing<=hard and len(missing&sep)==32
            groups.update(callOnly=missing,separateCallOnly=missing&sep)
        if panel=="historical":
            for k,case in cases.items():
                assert baseline.setdefault(k,case["distant"])==case["distant"]
                for arm in (("producer",) if test=="producers66" else ("siblings","production")):
                    selected[k,arm]=set(map(int,metrics[k,arm]["markedIDs"].split()))
        for group,keys in groups.items():
            refrows=[r for r in ref if (r["test"],r["panel"],r["group"])==(test,panel,group)]
            assert len(refrows)==(6 if test=="producers66" else 5)
            for r in refrows:
                burden.append(account(r,keys,cases,edits,metrics))
            if test=="turns67":
                shapes.extend(path_rows(group,keys,edits))
                union.extend(combined(group,keys,baseline,selected))
        if test=="producers66":
            graphs=indexed([r for w in waves for r in table(ROOT/w/"graphs.csv")
                            if r["view"]=="all" and r["issue"] in cases])
            assert graphs.keys()==cases.keys()
            for group,keys in groups.items():
                rr=[graphs[k] for k in keys]
                v=dict(panel=panel,group=group,reports=len(keys),
                       candidates=sum(int(proofs[k]["pool"]) for k in keys))
                for col in ("parsed","methods","nodes","edges","anchors","stack","lines","logs",
                            "frameCalls","extra_unique","extra_matchedLines","extra_rawLines","extra_deep_bothcall_roots"):
                    v[col]=sum(int(r[col]) for r in rr)
                    if col in ("logs","frameCalls","extra_rawLines","anchors","stack","lines","extra_deep_bothcall_roots"):
                        v[col+"Reports"]=sum(int(r[col])>0 for r in rr)
                v["noLogOrFrame"]=sum(not (int(r["logs"]) or int(r["frameCalls"])) for r in rr)
                v["silentMethod"]=sum(not (int(r["logs"]) or int(r["frameCalls"])) and
                                       int(r["extra_deep_bothcall_roots"])>0 for r in rr)
                v["noObservedSeed"]=sum(not (int(r["extra_deep_bothcall_roots"]) or
                                              int(r["extra_rawLines"])) for r in rr)
                visibility.append(v)
            channels=defaultdict(list)
            for k,g in graphs.items():
                logs=int(int(g["logs"])>0)
                frames=int(int(g["frameCalls"])>0)
                raw=int(int(g["extra_rawLines"])>0)
                methods=int(int(g["extra_deep_bothcall_roots"])>0)
                assert methods or not (logs or frames)
                channels[logs,frames,raw,methods].append(k)
            for (logs,frames,raw,methods),ids in sorted(channels.items()):
                active=sum(int(cases[k]["producerN"])>0 for k in ids)
                if not (methods or raw):
                    assert active==0
                coverage.append(dict(panel=panel,logCall=logs,frameCallOrThrow=frames,
                                     rawLine=raw,observedMethod=methods,reports=len(ids),
                                     hard=len(set(ids)&hard),active66=active,
                                     before=sum(hit(cases[k]["distant"]) for k in ids),
                                     after66=sum(hit(cases[k]["producer"]) for k in ids)))
        if panel=="historical":
            for k in sorted(missing):
                arm=PRIMARY[test]
                d=details[k]
                row=cases[k]
                d.update(issue=k,separate=row["separate"],edits=row["labels"],before=row["distant"])
                for key in ("marked","markedEdits","entered","enteredEdits"):
                    d[arm+"_"+key]=metrics[k,arm][key]
                d[arm+"_best"]=row[arm]
                if test=="turns67":
                    for name in TYPES:
                        values=[r for r in edits[k].values() if r["shape"]==name]
                        d[name]=len(values)
                        d[name+"Clean"]=sum(int(r["clean"]) for r in values)
    assert len(burden)==len(ref)
    dest.mkdir(exist_ok=True,parents=True)
    for name,rows in [("burden",burden),("shapes",shapes),("diagnostic",list(details.values())),
                      ("inputs",visibility),("joint",union),("availability",coverage)]:
        save(dest/(name+".csv"),rows)
    print("Verified",len(burden),"comparisons,",len(shapes),"shape counts,",len(details),"diagnostics")


if __name__=="__main__":
    main(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"transfers67")
