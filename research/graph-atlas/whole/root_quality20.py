"""Pre-graph anchor coverage, with whole-project resampling units."""
import csv
from collections import Counter
from pathlib import Path

ROOT=Path("whole/results/twentieth")


def load(name):
    with (ROOT/name).open() as f:
        rows=list(csv.DictReader(f))
    out={r["issue"]:r for r in rows}
    assert len(out)==len(rows)==39
    return out


def measure():
    roots=load("root-counts.csv")
    quality=load("quality.csv")
    assert quality.keys()==roots.keys()
    for k,r in roots.items():
        assert quality[k]["repo"]==r["repo"]
    out=[]
    for group,minimum,maximum in (("all",1,None),("one",1,1),("two",2,2),("three_plus",3,None)):
        rows=[r for k,r in roots.items() if int(quality[k]["accepted"])>=minimum and
              (maximum is None or int(quality[k]["accepted"])<=maximum)]
        byrepo=Counter(r["repo"] for r in rows)
        added=Counter(r["repo"] for r in rows if not int(r["logger"]) and int(r["stack"]))
        n=len(rows)
        logger=sum(int(r["logger"])>0 for r in rows)
        stack=sum(int(r["stack"])>0 for r in rows)
        either=logger+sum(added.values())
        both=logger+stack-either
        leave=[100*(either-logger-added[p])/(n-c) for p,c in byrepo.items() if c<n]
        out.append(dict(group=group,n=n,projects=len(byrepo),log=logger,stack=stack,both=both,
                        either=either,neither=n-either,added=either-logger,projects_added=len(added),
                        added_pp=100*(either-logger)/n if n else "",
                        omit_min_pp=min(leave,default=""),omit_max_pp=max(leave,default="")))
    path=ROOT/"root-quality.csv"
    with path.open("w") as f:
        w=csv.DictWriter(f,fieldnames=out[0],lineterminator="\n")
        w.writeheader()
        w.writerows(out)


if __name__=="__main__":
    measure()
