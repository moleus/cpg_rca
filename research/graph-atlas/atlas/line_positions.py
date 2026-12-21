"""Enumerate single-position perturbations on exactly the ten development graphs."""
import sys
from collections import defaultdict
from statistics import mean

import numpy as np

from .line_assess import DEV, MODELS, OUT, check_seal, choice, hit, index, rules, save
from .line_witness import ROOT, SCRATCH, keys, read_dump, seeds, walk, wave


def perturb(positions,exact):
    yield "all",0,0,exact
    yield "none",0,0,set()
    for (m,ln),s in sorted(positions.items()) or [((0,0),set())]:
        yield "drop_one",m,ln,exact-s
        yield "keep_one",m,ln,s


def variants(k,graph,edits,reference,position_count):
    methods,nodes,rev,role,archive = read_dump(k,graph)
    log,exact,_,_ = seeds(k,graph,methods,nodes,role)
    positions = defaultdict(set)
    for i in exact:
        ln,owner,*_ = nodes[i]
        positions[owner,ln].add(i)
    assert len(positions)==int(position_count)
    with np.load(SCRATCH/(k+".npz")) as f:
        bases = {model:f[model] for model in MODELS}
    size = len(methods)
    assert all(len(v)==size for v in bases.values())
    production = np.array([info[1]=="1" for info in methods.values()])
    isolated = np.array([max(archive.get(i,(-1,)*3)[1:])<0 for i in methods])
    for change,m,ln,subset in perturb(positions,exact):
        best,_ = walk("raw_exact",subset|log,nodes,rev,graph if change=="all" else None)
        if change=="all":
            assert all(best.get(i,(-1,))[0]==archive.get(i,(-1,))[0] for i in methods)
        two = production & np.array([best.get(i,(-1,))[0]==2 for i in methods])
        for model in MODELS:
            for arm,mask in [("line_two",two),("line_only",two&isolated)]:
                scores = rules.promote(bases[model],mask)
                for view in ("all","behavior"):
                    idx=[i-1 for i,role in edits.items() if view=="all" or role==view]
                    rank=rules.rank(scores,idx)
                    old=int(reference[k,model,view][arm])
                    if change=="all":
                        assert old==rank
                    yield dict(issue=k,view=view,model=model,arm=arm,change=change,owner=m,line=ln,
                               positions=len(positions),seeds=len(log|subset),promoted=int(mask.sum()),
                               eligible=len(idx),reached=sum(i+1 in best for i in idx),
                               before=old,after=rank,net=hit(rank)-hit(old))


def tables(data):
    parts=defaultdict(lambda:defaultdict(list))
    for r in data:
        parts[r["view"],r["model"],r["arm"],r["change"]][r["issue"]].append(r)
    for (view,model,arm,change),cases in parts.items():
        assert len(cases)==10
        def total(fn):
            return round(sum(mean(fn(x) for x in group) for group in cases.values()),8)
        yield dict(view=view,model=model,arm=arm,change=change,n=len(cases),runs=sum(map(len,cases.values())),
                   before=total(lambda r:hit(r["before"])),after=total(lambda r:hit(r["after"])),
                   gains=total(lambda r:r["net"]==1),losses=total(lambda r:r["net"]==-1),
                   reached=total(lambda r:r["reached"]),any_reach=total(lambda r:r["reached"]>0))


if __name__=="__main__":
    assert wave==DEV
    check_seal(sys.argv[2])
    graphs = {r["issue"]:r for r in choice.read(ROOT/wave/"graphs.csv") if r["view"]=="all"}
    roles = defaultdict(dict)
    for r in choice.read(OUT/"edits.csv"):
        if r["wave"]==DEV and r["model"]=="initialized":
            roles[r["issue"]][int(r["id"])]=r["role"]
    ref = {(r["issue"],r["model"],r["view"]):r for r in choice.read(OUT/"cases.csv") if r["wave"]==DEV}
    channels = index(OUT/"channels.csv")
    assert len(ref)==40 and set(roles)==set(keys())
    data = []
    for key in sorted(keys()):
        data.extend(variants(key,graphs[key],roles[key],ref,channels[key]["matchedLines"]))
    save("positions",data)
    save("position-summary",list(tables(data)))
