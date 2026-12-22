"""Reconcile published service ranks, then marginalize one repeat per scenario."""
from collections import Counter,defaultdict
import csv
from hashlib import sha256
from io import StringIO
from math import fsum
from pathlib import Path
import subprocess
import sys
from whole.fit_audit import ROOT,table,save,sign

OUT=ROOT/"repeats39"
PIN="61aee5224dc357846c9017a79742b81e2ff782aa"
PINS={"results.csv":"84907b58ac88736330f911c469e2ac673f4a822f6f93718482083d0d58537821",
      "stress.csv":"b1ce2d8931d283b6c92f84fa72b3312da5a0165da8c27df5c390f50f4a378f38"}
BASE="literal error_count error_change stack_change volume_change logs all scope templates templatesLogs".split()
METHODS=BASE+["proto","proto_logs"]


def original(name):
    raw=subprocess.check_output(["git","show",PIN+":research/rca-evidence/ob/"+name])
    assert sha256(raw).hexdigest()==PINS[name]
    return list(csv.DictReader(StringIO(raw.decode())))


def reconcile():
    simple={r["case"]:r for r in original("results.csv")}
    stress={(r["case"],r["mode"]):r for r in original("stress.csv")}
    stacks={(r["case"],r["mode"]):r for r in table(ROOT/"service-quality/stack-ranks.csv")}
    counts=table(ROOT/"service-quality/stack-counts.csv")
    assert len(simple)==len(counts)==30 and len(stress)==120 and len(stacks)==210
    for r in counts:
        case=r["case"]
        tmp=simple[case]
        assert tmp["pre"]==r["before_marked"] and tmp["post"]==r["after_marked"] and int(tmp["n"])==10
        assert stacks[case,"marker"]["same_scores"]=="1"
        for mode,variant,prefix in (("original","full",""),("no_frame","drop","noStack_")):
            s=stress[case,mode]
            ranks={k:int(tmp[prefix+k]) for k in BASE}
            for channel,alias in (("logs","logs"),("all","all+logs"),("scope","scoped+logs")):
                assert ranks[channel]==int(stacks[case,variant][channel])==int(s[alias])
            assert ranks["volume_change"]==int(s["volume"])
            ranks.update(proto=int(s["proto"]),proto_logs=int(s["proto+logs"]))
            yield dict(case=case,scenario=r["scenario"],target=r["target"],mode=mode,**ranks)


def choose_one(groups):
    dist={0:1}
    for values in groups:
        nxt=Counter()
        for d,count in dist.items():
            for value in values:
                nxt[d+value]+=count
        dist=nxt
    return dist


def compare(rows):
    for mode in ("original","no_frame"):
        data=[r for r in rows if r["mode"]==mode]
        assert len(data)==len({r["case"] for r in data})==30
        assert len({r["target"] for r in data})==4
        for method in METHODS:
            groups=defaultdict(list)
            targets=Counter()
            for r in data:
                assert 0<=r[method]<=10
                d=int(r["scope"]==1)-int(r[method]==1)
                groups[r["scenario"]].append(d)
                targets[r["target"]]+=d
            assert len(groups)==10 and all(len(v)==3 for v in groups.values())
            totals={k:sum(v) for k,v in groups.items()}
            dist=choose_one(groups.values())
            assert sum(dist.values())==59049
            assert sum(d*n for d,n in dist.items())*3==59049*sum(totals.values())
            yield dict(mode=mode,method=method,top1=sum(r[method]==1 for r in data),
                       mrr=round(fsum(1/r[method] for r in data if r[method])/30,6),
                       absent=sum(r[method]==0 for r in data),
                       diff_ranks=sum(r["scope"]!=r[method] for r in data),
                       delta_scope=sum(totals.values()),positive=sum(d>0 for d in totals.values()),
                       negative=sum(d<0 for d in totals.values()),p_scenario=sign(totals),p_service=sign(targets),
                       single_min=min(dist),single_max=max(dist),ties=dist.get(0,0),
                       scope_better=sum(n for d,n in dist.items() if d>0),
                       scope_worse=sum(n for d,n in dist.items() if d<0))


if __name__=="__main__":
    assert __debug__ and sys.argv[1:] in ([],["--verify"])
    OUT.mkdir(exist_ok=True)
    data=list(reconcile()) if not sys.argv[1:] else [
        {k:(int(v) if k in METHODS else v) for k,v in r.items()} for r in table(OUT/"ranks.csv")]
    save(OUT/"ranks.csv",data)
    result=list(compare(data))
    save(OUT/"comparisons.csv",result)
    print("verified",len(data),"rows",len(result),"comparisons and 59049 representative selections")
