"""Descriptive comparisons after prediction and label verification."""
from collections import Counter
from fractions import Fraction
from itertools import product
from math import comb

from fifteenth_verify import BASE, keyed, write
from intake18_verify import ARMS
from seventeenth_comparisons import chance

ROOT = BASE/"eighteenth/evaluation"


def comparisons():
    rows = keyed(ROOT/"cases.csv")
    totals = keyed(ROOT/"summary.csv","family","group","model")
    for scope in ("separate","related","disjoint"):
        cases = [v for v in rows.values() if v["family"]==scope or scope=="disjoint"]
        for group in ("primary","unique","outside"):
            data = [v for v in cases if group=="primary" or int(v[group])]
            for arm in (*ARMS,"uniform"):
                hits = {k:0 for k in (1,3,10)}
                rr = 0
                changes = Counter()
                for r in data:
                    if arm=="uniform":
                        n,m = int(r["pool"]),int(r["mapped"])
                        cumulative = 0
                        for k in range(1,31):
                            first = Fraction(comb(n-k,m-1),comb(n,m)) if m else 0
                            cumulative += first
                            rr += first/k
                            if k in hits:
                                assert chance(n,m,k)==cumulative
                                hits[k] += cumulative
                    else:
                        pos = int(r[arm])
                        for k in hits:
                            hits[k] += int(0<pos<=k)
                        if 0<pos<=30:
                            rr += Fraction(1,pos)
                        changes[r["repo"]] += int(0<pos<=10)-int(0<int(r["initialized"])<=10)
                p = ""
                if arm!="uniform":
                    ref = totals[scope,group,arm]
                    assert int(ref["hits"])==hits[10] and int(ref["reports"])==len(data)
                    if changes:
                        observed = abs(sum(changes.values()))
                        n = sum(abs(sum(a*b for a,b in zip(changes.values(),signs)))>=observed
                                for signs in product([-1,1],repeat=len(changes)))
                        p = n/2**len(changes)
                yield dict(family=scope,group=group,model=arm,reports=len(data),
                           **{"top"+str(k):round(float(v),9) if data else "" for k,v in hits.items()},
                           mrr30=round(float(rr/len(data)),9) if data else "",p_vs_initialized=p)


if __name__=="__main__":
    assert __debug__
    write(ROOT/"comparisons.csv",list(comparisons()))
