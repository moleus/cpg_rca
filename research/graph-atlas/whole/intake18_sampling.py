"""Exact availability with random selection without replacement, per observed excerpt."""
from collections import Counter, defaultdict
from fractions import Fraction
from math import comb

from fifteenth_verify import BASE, keyed, read, write
from fourteenth_retention import interval
from fourteenth_tables import sign

ROOT = BASE/"eighteenth"
BUDGETS = (1,2,3,5,10)
RULES = ("first","last","ends","random")


def failure(items, n, rule):
    k = min(n,len(items))
    if not k:
        return Fraction(1)
    if rule=="random":
        return Fraction(comb(items.count(False),k),comb(len(items),k))
    if rule=="ends":
        take = items[:(k+1)//2] + items[len(items)-k//2:]
    elif rule=="first":
        take = items[:k]
    else:
        assert rule=="last"
        take = items[-k:]
    assert len(take)==k
    return Fraction(int(not any(take)))


def probabilities():
    obs = keyed(ROOT/"observations.csv")
    raw = defaultdict(list)
    for r in read(ROOT/"individual.csv"):
        key,kind = r["issue"],r["channel"]
        assert obs[key]["repo"]==r["repo"] and kind in ("anchors","stack")
        items = raw[key,kind]
        assert int(r["ordinal"])==1+len(items)
        items.append(int(r["matches"])>0)
    for key,r in obs.items():
        logs,frames = raw[key,"anchors"],raw[key,"stack"]
        assert len(logs)==int(r["recognized"]) and len(frames)==int(r["frames"])
        assert any(logs)==bool(int(r["anchors"])) and any(frames)==bool(int(r["stack"]))
        assert logs[0]==bool(int(r["first"]))
        assert any(frames[:1])==bool(int(r["frames1"]))
        assert any(frames[:5])==bool(int(r["frames5"]))
        assert any(frames[:10])==bool(int(r["frames10"]))
        for n in BUDGETS:
            for rule in RULES:
                a,b = failure(logs,n,rule),failure(frames,n,rule)
                yield dict(issue=key,repo=r["repo"],budget=n,selection=rule,
                           log=1-a,stack=1-b,combined=1-a*b)


def estimates(rows):
    for n in BUDGETS:
        ref = {r["issue"]:r for r in rows if r["budget"]==n and r["selection"]=="first"}
        assert len(ref)==35
        for rule in RULES:
            sub = [r for r in rows if r["budget"]==n and r["selection"]==rule]
            sizes = Counter(r["repo"] for r in sub)
            for endpoint in ("log","stack","combined"):
                total = sum(r[endpoint] for r in sub)
                changes,paired = Counter(), Counter()
                for r in sub:
                    x = r[endpoint]-ref[r["issue"]][endpoint]
                    changes[r["repo"]] += float(x)
                    paired[(x>0)-(x<0)] += 1
                lo,hi = interval(changes,sizes)
                yield dict(budget=n,selection=rule,endpoint=endpoint,reports=len(sub),repos=len(sizes),
                           expected_reports=round(float(total),6),improved=paired[1],worse=paired[-1],
                           vs_first_pp=round(100*sum(changes.values())/len(sub),3),
                           lo_pp=lo,hi_pp=hi,p_project=sign(changes) if rule!="random" else "")


if __name__=="__main__":
    assert __debug__
    data = list(probabilities())
    assert len(data)==700
    write(ROOT/"sampling-cases.csv",data)
    write(ROOT/"sampling.csv",list(estimates(data)))
