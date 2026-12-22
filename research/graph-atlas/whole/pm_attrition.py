"""Decompose historical wide-channel losses without changing any score."""
import csv
import lzma
import math
import sys
from collections import Counter,defaultdict

from pm_public import HERE,by,read


def classify(s,depth,steps,seeds,edges):
    if not seeds:
        assert depth<0
        return "no_start"
    if depth<0:
        return "no_path"
    if depth>=steps:
        assert not int(s["wide_q"])
        return "past_stop"
    if int(s["wide_q"]):
        return "positive"
    # On a shortest path no vertex repeats. The sum of its d outgoing
    # degrees is at most E, their product at most (E/d)**d by AM-GM.
    # Use slack for the two binary64 operations per hop and the final
    # deposit. Even at 1e-318 the subnormal spacing is below 5e-6
    # relative. All earlier partial products are at least as large.
    assert 0<depth<=edges
    bound=math.log10(.14/seeds)+depth*math.log10(.84*depth/edges)
    return "rounded" if bound>-318 else "precision_unresolved"


def trace(panel):
    d=HERE/("pm-"+panel)
    ev=d/"evaluation"
    inventory=by(read(d/"inventory.csv"),"issue")
    channels=by(read(d/"channels.csv"),"issue","channel")
    cases=by([r for r in read(ev/"cases.csv") if r["model"]=="registered" and r["view"]=="all"],"issue")
    signals=by(read(ev/"signals.csv"),"issue","id")
    keys=defaultdict(set)
    for (k,),r in inventory.items():
        keys[r["wave"]].add(k)
    for wave,subset in keys.items():
        with lzma.open(HERE/wave/"methods.tsv.xz","rt") as f:
            header=next(f).rstrip("\n").split("\t")
            assert header[19]=="all_deep_receiver"
            for row in f:
                k,i,_=row.split("\t",2)
                if k not in subset or (k,i) not in signals:
                    continue
                s=signals.pop((k,i))
                depth=int(row.split("\t",20)[19])
                assert bool(int(s["wide_reached"]))==(depth>0) and depth!=0,(k,i,depth)
                c=channels[k,"wide"]
                steps,seeds=int(c["steps"]),int(c["seeds"])
                state=classify(s,depth,steps,seeds,int(inventory[k,]["edges"]))
                yield dict(panel=panel,wave=wave,issue=k,overlap=cases[k,]["overlap"],id=i,
                           seeds=seeds,depth=depth,steps=steps,state=state,exact_q=s["exact_q"],
                           wide_q=s["wide_q"],call_q=s["call_q"],agreement=s["agreement_usable"])
    assert not signals


def verify(panel,write=False):
    data=list(trace(panel))
    dst=HERE/("pm-"+panel)/"evaluation/attrition.csv"
    if write:
        with dst.open("w",newline="") as f:
            w=csv.DictWriter(f,fieldnames=list(data[0]),lineterminator="\n")
            w.writeheader()
            w.writerows(data)
    assert read(dst)==[{k:str(v) for k,v in row.items()} for row in data]
    order="no_start no_path past_stop precision_unresolved rounded positive".split()
    by_report=defaultdict(list)
    for r in data:
        by_report[r["issue"]].append(r["state"])
    print(panel,"edits",Counter(r["state"] for r in data))
    print(panel,"reports",Counter(max(g,key=order.index) for g in by_report.values()))


if __name__=="__main__":
    assert __debug__ and sys.argv[1] in ("dev","transfer")
    verify(sys.argv[1],sys.argv[2:]==["--write"])
