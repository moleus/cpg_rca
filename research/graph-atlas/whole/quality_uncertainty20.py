"""Descriptive project sensitivity of the 39 selected reports, no outcome access."""
from collections import defaultdict
import csv
from pathlib import Path
import random

BASE=Path("whole/results/twentieth")
SEED=20261222
DRAWS=20000


def table(name):
    with (BASE/(name+".csv")).open() as f:
        rows=list(csv.DictReader(f))
    keyed={r["issue"]:r for r in rows}
    assert len(keyed)==len(rows)==39
    return keyed


def ratios(by_project,draws):
    pairs=[tuple(map(sum,zip(*by_project[p]))) for p in sorted(by_project)]
    assert len(pairs)==16
    a,b=map(sum,zip(*pairs))
    assert 0<=a<=b and b>0
    leave=[(a-x)/(b-y) for x,y in pairs if y!=b]
    assert len(leave)==16
    fractions=[]
    for group in draws:
        x,y=map(sum,zip(*(pairs[i] for i in group)))
        if y:
            fractions.append(x/y)
    fractions.sort()
    nonzero=[x/y for x,y in pairs if y]
    nx,ny=map(sum,zip(*by_project["netbeans"]))
    return dict(numerator=a,denominator=b,pooled=a/b,projects=len(nonzero),equal_project=sum(nonzero)/len(nonzero),
                without_netbeans=(a-nx)/(b-ny),min_omit=min(leave),max_omit=max(leave),
                draws=len(fractions),p025=fractions[int(len(fractions)*.025)],p975=fractions[int(len(fractions)*.975)])


def compute():
    q=table("quality")
    lines=table("line-quality")
    roots=table("root-counts")
    assert q.keys()==lines.keys()==roots.keys()
    metrics=defaultdict(lambda:defaultdict(list))
    for k,r in q.items():
        p=r["repo"]
        assert p==lines[k]["repo"]==roots[k]["repo"]
        l={a:int(v) for a,v in lines[k].items() if a not in ("repo","issue")}
        log=l["methods"]>0
        stack=int(roots[k]["stack"])>0
        assert int(roots[k]["logger"])==l["methods"]
        assert r["accepted"]==str(l["lines"]) and r["accepted_error"]==str(l["errors"])
        assert l["error_methods"]<=l["methods"]
        for name,value in dict(single=l["lines"]==1,three_times=int(r["distinct_ticks"])>=3,
                               has_error=l["errors"]>0,has_frame=int(r["frame_records"])>0,
                               log=log,stack=stack,either=log or stack,stack_only=stack and not log,
                               neither=not log and not stack,loss_error=log and not l["error_methods"],
                               loss_first=log and not l["first"],loss_last=log and not l["last"]).items():
            metrics[name][p].append((int(value),1))
        for name,x,y in (("matched","matched","lines"),("unique","unique","lines"),
                         ("distinct_matched","distinct_matched","distinct"),("error_matched","error_matched","errors")):
            metrics[name][p].append((l[x],l[y]))
        metrics["with_error_loss"][p].append((int(l["errors"]>0 and log and not l["error_methods"]),int(l["errors"]>0)))
        metrics["matched_given_multiple"][p].append((int(l["lines"]>=2 and log),int(l["lines"]>=2)))
        metrics["matched_given_single"][p].append((int(l["lines"]==1 and log),int(l["lines"]==1)))
    rng=random.Random(SEED)
    groups=[[rng.randrange(16) for _ in range(16)] for _ in range(DRAWS)]
    data=[dict(metric=k,**ratios(v,groups)) for k,v in metrics.items()]
    with (BASE/"sensitivity.csv").open("w") as f:
        w=csv.DictWriter(f,fieldnames=data[0],lineterminator="\n")
        w.writeheader()
        w.writerows(data)


if __name__=="__main__":
    assert __debug__
    compute()
