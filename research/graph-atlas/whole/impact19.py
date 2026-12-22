"""Separate availability, reorderings, top-ten churn and changes on edited methods."""
import csv
import sys
from whole.verify19 import keys


def rows():
    summary=keys("evaluation/summary","family","group","model")
    cases=keys("evaluation/cases")
    receipt=keys("ranks","issue","model")
    channels=keys("pathmass","issue","channel")
    masks=keys("masks")
    items=[]
    for k,c in cases.items():
        b=receipt[k,"registered"]
        for model in ["mass_"+v for v in ("exact","wide","call","data","agreement")]:
            v=receipt[k,model]
            positive={ch:int(channels[k,ch]["nonzero"])>0 for ch in ("exact","wide","call")}
            positive["data"]=positive["exact"] or positive["wide"]
            positive["agreement"]=positive["data"] and positive["call"]
            available=positive[model[5:]]
            reorder=b["ranks"]!=v["ranks"]
            churn=set(b["top10"].split())!=set(v["top10"].split())
            x,y=int(c["registered"]),int(c[model])
            assert bool(x)==bool(y)
            assert not reorder or available
            assert not (churn or x!=y) or reorder
            assert not (0<x<=10<y or 0<y<=10<x) or churn
            items.append(dict(issue=k,family=c["family"],primary=int(masks[k]["primary"]),model=model,
                              signal=int(available),changed=int(reorder),top_changed=int(churn),
                              better=int(y<x),worse=int(y>x),same=int(x==y and x>0),no_label=int(x==0),
                              gains=int(0<y<=10<x),losses=int(0<x<=10<y)))
    for (f,group,m),ref in summary.items():
        if group not in ("primary","intake","outside","unique","secondary","stock") or not m.startswith("mass_"):
            continue
        def use(r):
            if r["family"]!=f or r["model"]!=m:
                return False
            if group=="intake":
                return True
            if group=="secondary":
                return not r["primary"] and int(masks[r["issue"]]["clean"])
            if not r["primary"]:
                return False
            return group=="primary" or (not int(cases[r["issue"]]["recovery"]) if group=="stock" else int(masks[r["issue"]][group]))
        data=[r for r in items if use(r)]
        assert len(data)==int(ref["reports"])
        totals={c:sum(r[c] for r in data) for c in list(items[0])[4:]}
        assert totals["gains"]==int(ref["gains"]) and totals["losses"]==int(ref["losses"])
        assert sum(totals[c] for c in ("better","worse","same","no_label"))==len(data)
        yield dict(family=f,group=group,model=m,reports=len(data),**totals)


if __name__=="__main__":
    assert __debug__
    data=list(rows())
    out=csv.DictWriter(sys.stdout,fieldnames=data[0],lineterminator="\n")
    out.writeheader()
    out.writerows(data)
