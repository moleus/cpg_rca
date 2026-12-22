"""Public paired audit of branches72 with project-level counts and the fixed miss cohorts."""
from collections import Counter, defaultdict
from pathlib import Path
import sys

from whole.fit_audit import ROOT, indexed, table, save
from whole.transfer_audit67 import OLD, hit, block_p, family

ARMS=("branch","plain","length","rotated")
GROUPS=("hard","separateHard","all","callOnly","separateCallOnly")


def ceiling_credit(baseline_hit,marked_count):
    # A report with several marked edits is still just one potential hit.
    return int(bool(baseline_hit or marked_count))


def collect(path):
    def records(pattern):
        return [r for w in OLD for r in table(path/pattern.format(w))]
    cases=indexed(records("{}-reports.csv"))
    proofs=indexed(records("{}-proofs.csv"))
    old=indexed([r for w in OLD for r in table(ROOT/"turns67"/(w+"-reports.csv"))])
    graphs=indexed([r for w in OLD for r in table(ROOT/w/"graphs.csv")
                    if r["view"]=="all" and r["issue"] in cases])
    calls={r["issue"] for r in table(Path("results/directions67.csv")) if int(r["callOnly"])}
    assert cases.keys()==graphs.keys()==proofs.keys()==old.keys() and calls<=cases.keys()
    labels=defaultdict(dict)
    for r in records("{}-edits.csv"):
        k=r["issue"]
        i=int(r["id"])
        assert k in cases and i not in labels[k] and 1<=i<=int(proofs[k]["pool"])
        labels[k][i]=r
    obs={}
    for r in records("movements/{}.csv"):
        k,arm=r["issue"],r["arm"]
        assert k in cases and arm in ARMS and (k,arm) not in obs
        obs[k,arm]=r
    assert len(obs)==4*len(cases)
    hard={k for k in cases if int(cases[k]["difficult"])}
    sep={k for k in hard if int(cases[k]["separate"])}
    groups=dict(hard=hard,separateHard=sep,all=set(cases),callOnly=calls,separateCallOnly=calls&sep)
    assert calls<=hard and [len(groups[g]) for g in GROUPS]==[145,101,228,41,32]
    result={}
    for k,c in cases.items():
        p=proofs[k]
        g=graphs[k]
        assert all(c[x]==old[k][x] for x in ("repo","difficult","wave","separate","labels","distant"))
        assert p["graph"]==g["digest"] and len(labels[k])==int(c["labels"])
        targets=labels[k]
        for col in ("distant",*ARMS):
            assert min((int(t[col]) for t in targets.values()),default=0)==int(c[col])
        for arm in ARMS:
            r=obs[k,arm]
            assert r["distant"]==p["distant"] and r["order"]==p[arm] and r["route"]==p[arm+"Route"]
            assert r["pool"]==p["pool"] and r["methods"]==g["methods"]
            assert r["roots"]==g["extra_deep_bothcall_roots"]
            assert r["support"]==c["supported"]==old[k]["productionN"]
            assert r["routeTop"]==c[arm+"Top"]
            if arm=="branch":
                assert r["entered"]==c["entered"]
            if arm=="rotated":
                assert c["branchTop"]==c["rotatedTop"]
            before,after=int(c["distant"]),int(c[arm])
            incoming=set(map(int,r["inIDs"].split()))
            outgoing=set(map(int,r["outIDs"].split()))
            assert not incoming & outgoing and all(1<=i<=int(p["pool"]) for i in incoming|outgoing)
            assert len(incoming)==int(r["entered"]) and len(outgoing)==int(r["dropped"])
            assert int(r["afterN"])-int(r["beforeN"])==len(incoming)-len(outgoing)
            assert incoming & targets.keys()=={i for i,t in targets.items() if int(t["distant"])>10>=int(t[arm])}
            assert outgoing & targets.keys()=={i for i,t in targets.items() if int(t["distant"])<=10<int(t[arm])}
            marked=sum(int(t[arm+"Route"])>0 for t in targets.values())
            assert marked==int(r["markedEdits"])
            route_hits=sum(hit(t[arm+"Route"]) for t in targets.values())
            assert route_hits<=marked and route_hits<=int(r["routeTop"])
            assert int(r["routeTop"])<=10 and int(r["beforeN"])<=10 and int(r["afterN"])<=10
            assert int(r["enteredEdits"])==len(incoming & targets.keys())
            assert int(r["droppedEdits"])==len(outgoing & targets.keys())
            n=int(r["support"])
            assert 0<=int(r["prodRoots"])<=int(r["roots"])
            if not int(r["prodRoots"]):
                assert n==0
            if not n:
                assert p[arm]==p["distant"]
            a,b=hit(before),hit(after)
            assert a or not b or marked
            result[k,arm]=dict(reports=1,edits=len(targets),pool=int(p["pool"]),
                noP7=int(not int(r["roots"])),noProdStart=int(not int(r["prodRoots"])),
                noLogFrameNode=int(not (int(g["logs"]) or int(g["frameCalls"]))),
                noSupport=int(n==0),noRouteTop=int(r["routeTop"]=="0"),
                supported=n,markedEdits=marked,markedReports=int(marked>0),
                topRoutes=int(r["routeTop"]),routeHitEdits=route_hits,routeHitReports=int(route_hits>0),
                topSlotsBefore=int(r["beforeN"]),topSlotsAfter=int(r["afterN"]),
                noEntry=int(not incoming),changedSet=int(bool(incoming or outgoing)),
                entered=len(incoming),enteredEdits=int(r["enteredEdits"]),enteredOther=len(incoming)-int(r["enteredEdits"]),
                dropped=len(outgoing),
                droppedEdits=int(r["droppedEdits"]),rankUp=int(r["up"]),rankDown=int(r["down"]),
                bestUp=int(0<after<before),bestDown=int(0<before<after),
                upInTop=int(0<after<before<=10),downInTop=int(0<before<after<=10),
                before=a,hits=b,gained=int(b>a),lost=int(a>b),ceiling=ceiling_credit(a,marked))
    return groups,cases,result


def paired(rows,cases,left,right):
    by_repo=Counter()
    by_family=Counter()
    gains=[]
    losses=[]
    by_case={}
    for k in sorted(rows):
        c=cases[k]
        delta=hit(c[right])-hit(c[left])
        if delta:
            (gains if delta>0 else losses).append(k)
        by_case[k]=delta
        by_repo[c["repo"]]+=delta
        by_family[family(c["repo"])]+=delta
    return dict(gains=" ".join(gains),losses=" ".join(losses),
                pReport=f"{block_p(by_case):.8g}",pRepo=f"{block_p(by_repo):.8g}",
                pFamily=f"{block_p(by_family):.8g}")


def crossings(path,cases,groups):
    """First archived P7 sequence for every edit entering or leaving the primary top ten."""
    for wave in OLD:
        known={(r["issue"],r["id"]):r for r in table(ROOT/"turns67"/(wave+"-edits.csv"))}
        for r in table(path/(wave+"-edits.csv")):
            k=r["issue"]
            t=known.pop((k,r["id"]))
            assert r["distant"]==t["distant"]
            delta=hit(r["branch"])-hit(r["distant"])
            if delta:
                c=cases[k]
                yield dict(**r,seq=t["seq"],shape=t["shape"],production=t["clean"],
                           call=t["call"],data=t["data"],hard=c["difficult"],separate=c["separate"],
                           callOnly=int(k in groups["callOnly"]),editDelta=delta,
                           reportDelta=hit(c["branch"])-hit(c["distant"]))
        assert not known


def main(path):
    groups,cases,info=collect(path)
    totals,projects,comparisons,individual=[],[],[],[]
    indexed_summary={(r["group"],r["arm"]):r for r in table(path/"summary.csv")}
    for name in GROUPS:
        keys=groups[name]
        within=defaultdict(set)
        for k in keys:
            within[cases[k]["repo"]].add(k)
        for arm in ARMS:
            def summarize(ids):
                return {col:sum(info[k,arm][col] for k in ids) for col in info[next(iter(ids)),arm]}
            overall=summarize(keys)
            comparison=paired(keys,cases,"distant",arm)
            assert overall["hits"]-overall["before"]==overall["gained"]-overall["lost"]
            assert overall["hits"]<=overall["ceiling"]<=len(keys)
            if arm!="rotated":
                ref,=[r for r in table(ROOT/"transfers67/burden.csv") if r["test"]=="turns67"
                      and r["group"]==name and r["arm"]=="production"]
                assert all(overall[col]==int(ref[other]) for col,other in
                           (("ceiling","ceiling"),("markedEdits","matchedEdits"),
                            ("markedReports","matchedReports"),("supported","proposals")))
            if name in GROUPS[:3]:
                row=indexed_summary.pop((name,arm))
                assert all(int(row[c])==overall[c] for c in ("before","hits","gained","lost"))
                assert int(row["active"])==len(keys)-overall["noRouteTop"]
                assert all(row[c]==comparison[c] for c in ("gains","losses"))
            totals.append(dict(group=name,arm=arm,repos=len(within),**overall,**comparison))
            for repo,ids in sorted(within.items()):
                projects.append(dict(group=name,repo=repo,arm=arm,**summarize(ids)))
            if arm!="branch":
                cmp=paired(keys,cases,arm,"branch")
                comparisons.append(dict(group=name,control=arm,controlHits=overall["hits"],
                        branchHits=sum(hit(cases[k]["branch"]) for k in keys),
                        branchOnly=len(cmp["gains"].split()),controlOnly=len(cmp["losses"].split()),**cmp))
    assert not indexed_summary
    for k,c in sorted(cases.items()):
        r=info[k,"branch"]
        individual.append(dict(issue=k,repo=c["repo"],difficult=c["difficult"],separate=c["separate"],
                       callOnly=int(k in groups["callOnly"]),distant=c["distant"],
                       **{a:c[a] for a in ARMS},**{key:r[key] for key in
                          ("noP7","noProdStart","noLogFrameNode","noSupport","noRouteTop","supported",
                           "markedEdits","routeHitReports","entered","enteredEdits","dropped","droppedEdits","gained","lost")}))
    for stem,rows in (("totals",totals),("projects",projects),("paired",comparisons),("cases",individual)):
        save(path/(stem+".csv"),rows)
    changes=list(crossings(path,cases,groups))
    for r in totals:
        if r["arm"]=="branch":
            part=[v for v in changes if v["issue"] in groups[r["group"]]]
            assert sum(v["editDelta"]==1 for v in part)==r["enteredEdits"]
            assert sum(v["editDelta"]==-1 for v in part)==r["droppedEdits"]
    save(path/"crossings.csv",changes)
    print("Verified",len(cases),"cases,",len(totals),"cohort rows,",len(projects),"project rows")


if __name__=="__main__":
    assert __debug__
    main(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"branches72")
