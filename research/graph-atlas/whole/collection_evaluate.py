"""Audit all collection score receipts, then join the two previous label sets."""
import sys
from collections import Counter, defaultdict

import numpy as np

from collection_seal import DEST, VARIANTS, RESULTS, batches, read, sha, write
from routes_evaluate import checked, published, LINE

WAVES = ("seventeenth","eighteenth")
SEED = "TUSCANY-2229"


def replay():
    inputs = {r["issue"]:r for r in read(DEST/"readers.csv")}
    scores = {(r["issue"],r["arm"]):r for r in read(DEST/"scores.csv")}
    events = defaultdict(list)
    for r in read(DEST/"witnesses.csv"):
        events[r["issue"]].append(r)
    views = {}
    for w in WAVES:
        for k,rows in batches(w,{i for i,r in inputs.items() if r["wave"]==w}):
            meta = inputs.pop(k)
            assert sha("".join("\t".join(r[:3])+"\n" for r in rows).encode())==meta["candidate_order"]
            base = np.array([float(r[4] or 0.) for r in rows])
            ids = [r[1] for r in rows]
            assert len(ids)==len(set(ids))==int(meta["pool"])
            hits = events.pop(k,[])
            cnt = Counter(r["kind"] for r in hits)
            assert all(cnt[a]==int(meta[a]) for a in ("same","different","unknown","external"))
            for a in VARIANTS:
                r = scores.pop((k,a))
                authors = {v["writer"] for v in hits if a=="name" or v["kind"]==a}
                assert len(authors)==int(r["writers"])
                active = 1<=len(authors)<=9
                assert (authors if active else set())==set(r["ids"].split())
                assert r["status"]==("baseline" if a=="base" else "active" if active else "overflow" if authors else "empty")
                v = checked(base,ids,r)
                views[k,a] = (w,ids,v,authors,r["status"])
    assert not scores and not inputs and not events and len(views)==56
    print("ALL_56_VERIFIED")
    return views


def evaluate(views):
    roles = {(r["issue"],r["id"]):r["role"] for w in WAVES
             for r in read(RESULTS.parents[1]/("results/"+w+"-roles.csv"))}
    prior = {(r["issue"],r["id"]):int(r["base"]) for r in read(LINE/"edits.csv")
             if r["wave"]=="seventeenth" and r["model"]=="initialized"}
    prior.update({(r["issue"],r["id"]):int(r["initialized"])
                  for r in read(RESULTS/"eighteenth/evaluation/edits.csv")})
    assert roles.keys()==prior.keys() and len(prior)==32
    edits,cases,summary = [],[],[]
    for k,i in sorted(prior):
        for a in VARIANTS:
            w,ids,v,authors,status = views[k,a]
            rank = int((v>=v[ids.index(i)]).sum())
            if status!="active":
                assert rank==prior[k,i]
            edits.append(dict(wave=w,issue=k,id=i,role=roles[k,i],arm=a,linked=int(i in authors),
                              status=status,before=prior[k,i],after=rank))
    for k in sorted({i for i,_ in prior}):
        for a in VARIANTS:
            w,_,_,_,status = views[k,a]
            for label in ("all","behavior"):
                chosen = [r for r in edits if r["issue"]==k and r["arm"]==a and
                          (label=="all" or r["role"]==label)]
                cases.append(dict(wave=w,issue=k,arm=a,label=label,status=status,keys=len(chosen),
                                  linked=sum(r["linked"] for r in chosen),
                                  before=min((r["before"] for r in chosen),default=0),
                                  after=min((r["after"] for r in chosen),default=0)))
    for group,test in (("seed",lambda r:r["issue"]==SEED),("other13",lambda r:r["issue"]!=SEED),
                       ("ten",lambda r:r["wave"]==WAVES[0]),
                       ("other3",lambda r:r["wave"]==WAVES[1] and r["issue"]!=SEED)):
        for label in ("all","behavior"):
            for a in VARIANTS:
                part = [r for r in cases if r["arm"]==a and r["label"]==label and test(r)]
                c = Counter(r["status"] for r in part)
                pairs = [(r["before"],r["after"]) for r in part]
                summary.append(dict(group=group,label=label,arm=a,n=len(part),linked=sum(r["linked"]>0 for r in part),
                    active=c["active"],empty=c["empty"],overflow=c["overflow"],
                    gains=sum(0<y<=10<x for x,y in pairs),losses=sum(0<x<=10<y for x,y in pairs),
                    up=sum(0<y<x for x,y in pairs),down=sum(0<x<y for x,y in pairs),
                    top1=sum(y==1 for x,y in pairs),top10=sum(0<y<=10 for x,y in pairs),
                    mrr30=round(sum(1/y for x,y in pairs if 0<y<=30)/len(part),9)))
    for name,data in (("cases",cases),("edits",edits),("summary",summary)):
        write(DEST/(name+".csv"),data)
        print(name,len(data))


if __name__=="__main__":
    assert __debug__ and len(sys.argv)==2
    published(sys.argv[1],DEST,("readers","witnesses","scores"))
    evaluate(replay())
