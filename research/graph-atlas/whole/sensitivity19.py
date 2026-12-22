"""Exploratory only. Do root edits or the JDK fallback explain the observed losses?"""
from collections import Counter, defaultdict
from itertools import product
import csv
import sys
from whole.verify19 import keys,table


def pvalue(changes):
    if len(changes)<2:
        return ""
    net=abs(sum(changes.values()))
    shifts=[x for x in changes.values() if x]
    n=sum(abs(sum(w*x for w,x in zip(signs,shifts)))>=net for signs in product([-1,1],repeat=len(shifts)))
    return n/2**len(shifts)


def analyze():
    edits=defaultdict(list)
    for r in table("evaluation/edits"):
        edits[r["issue"]].append(r)
    raw=keys("evidence/coverage")
    cases=keys("evaluation/cases")
    effects=keys("evidence/effects","family","group","cut_name","endpoint")
    for group in ("separate","related","legacy"):
        all_keys=[k for k,r in cases.items() if r["family"]==group]
        sets=dict(intake=all_keys,stock=[k for k in all_keys if not int(cases[k]["recovery"])],
                  disjoint=[k for k in all_keys if int(cases[k]["clean"]) and k not in ("ARROW-401","ARROW-402")],
                  no_root_edit=[k for k in all_keys if edits[k] and not any(int(e["role"]) for e in edits[k])],
                  primary=[k for k in all_keys if int(cases[k]["primary"])])
        for subset,index in sets.items():
            for kind in ("any","nonroot"):
                cap=24
                before=after=lost=won=preserved=0
                available=0
                blocks=Counter()
                for k in index:
                    labels=[e for e in edits[k] if kind=="any" or int(e["role"])==0]
                    available+=int(bool(labels))
                    full=any(0<int(e["deep_receiver"])<=cap for e in labels)
                    cut=any(0<int(e["first_both"])<=cap for e in labels)
                    if kind=="any":
                        assert int(raw[k]["full_path"])==full and int(raw[k]["first_both_path"])==cut
                    before+=full
                    after+=cut
                    lost+=full and not cut
                    won+=cut and not full
                    preserved+=int(full and not cut and int(raw[k]["first_both_root"]))
                    blocks[cases[k]["repo"]]+=cut-full
                p=pvalue(blocks)
                if kind=="any" and subset=="intake":
                    ref=effects[group,"all","first_both","path"]
                    assert [before,after,lost,won]==[int(ref[c]) for c in ("full","cut","lost","gained")]
                    assert p==float(ref["p_project"]) if len(blocks)>1 else p==ref["p_project"]==""
                yield dict(family=group,subset=subset,target=kind,n=len(index),with_target=available,
                           projects=len(blocks),full=before,first=after,lost=lost,gained=won,
                           lost_with_root=preserved,p_project=p)


if __name__=="__main__":
    assert __debug__
    data=list(analyze())
    out=csv.DictWriter(sys.stdout,fieldnames=data[0],lineterminator="\n")
    out.writeheader()
    out.writerows(data)
