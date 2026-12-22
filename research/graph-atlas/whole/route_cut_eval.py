"""Recheck pooled rankings, then aggregate cuts with one vote per report."""
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean

import numpy as np

from route_cuts import SAVE, ARMS, W
from routes_evaluate import BASES, OUT, batches, checked, published, read, sha, write


def verify(cache):
    trials = {(r["issue"],r["case"]):r for r in read(SAVE/"trials.csv")}
    scores = {(r["issue"],r["case"],r["model"],r["arm"]):r for r in read(SAVE/"scores.csv")}
    keys = sorted({k for k,c in trials})
    assert len(keys)==10 and len(scores)==len(trials)*len(ARMS)*2
    verified = {}
    for k,rows in batches(W,keys):
        order = sha("".join("\t".join(r[:3])+"\n" for r in rows).encode())
        ids = [r[1] for r in rows]
        seen = {}
        with np.load(cache/W/(k+".npz"),allow_pickle=False) as f:
            for m in BASES:
                base = f[m]
                for (key,t),r in trials.items():
                    if key!=k:
                        continue
                    assert r["order"]==order and len(ids)==len(set(ids))==int(r["pool"])
                    for a in ARMS:
                        tag = (k,t,m,a)
                        item = scores[tag]
                        sig = tuple(item[z] for z in ("model","ids","scores","ahead","cutoff","tied","promoted"))
                        if sig not in seen:
                            seen[sig] = checked(base,ids,item)
                        verified[tag] = (ids,seen[sig])
    assert verified.keys()==scores.keys()
    print("verified",len(verified),flush=True)
    return trials,scores,verified


def evaluate(trials,scores,verified):
    targets = defaultdict(list)
    for r in read(OUT/"edits.csv"):
        if r["wave"]==W:
            targets[r["issue"],r["model"]].append(r)
    assert sum(map(len,targets.values()))==48
    edits,items = [],[]
    totals = defaultdict(lambda:defaultdict(list))
    for (k,t),r in trials.items():
        for m in BASES:
            ranks = {}
            for e in targets[k,m]:
                i = e["id"]
                part = dict(issue=k,case=t,model=m,id=i,role=e["role"])
                for a in ARMS:
                    ids,v = verified[k,t,m,a]
                    rank = int((v>=v[ids.index(i)]).sum())
                    if a=="base" or (t=="0" and a in ARMS[:5]):
                        assert rank==int(e[a])
                    part[a] = rank
                edits.append(part)
                ranks[i] = part
            for view in ("all","behavior"):
                group = [v for v in ranks.values() if view=="all" or v["role"]==view]
                out = dict(issue=k,case=t,model=m,view=view,keys=len(group))
                for a in ARMS:
                    x = out[a] = min((z[a] for z in group),default=0)
                    y = out["base"]
                    before,after = 0<y<=10,0<x<=10
                    totals[r["variant"],m,view,a][k].append(dict(active=int(scores[k,t,m,a]["promoted"])>0,
                        wins=after and not before,losses=before and not after,top1=x==1,top10=after,
                        up=0<x<y,down=0<y<x,mrr30=1/x if 0<x<=30 else 0))
                items.append(out)
    by_report,summary = [],[]
    for (variant,m,view,a),parts in sorted(totals.items()):
        assert len(parts)==10
        key = dict(variant=variant,model=m,view=view,arm=a)
        per_case = []
        for k,rows in sorted(parts.items()):
            vals = {c:mean(z[c] for z in rows) for c in rows[0]}
            per_case.append(vals)
            by_report.append(dict(**key,issue=k,n=len(rows),**{c:round(v,9) for c,v in vals.items()}))
        summary.append(dict(**key,reports=len(parts),trials=sum(map(len,parts.values())),
            **{c:round(sum(r[c] for r in per_case)/(10 if c=="mrr30" else 1),9) for c in per_case[0]}))
    for name,data in (("edits",edits),("cases",items),("by-report",by_report),("summary",summary)):
        write(SAVE/(name+".csv"),data)
        print(name,len(data))


if __name__=="__main__":
    assert __debug__ and len(sys.argv)==3
    published(sys.argv[1],SAVE,("trials","scores","writers","conflicts"))
    evaluate(*verify(Path(sys.argv[2])))
