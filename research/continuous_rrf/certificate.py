"""Global oracle for a single equal-weight RRF k on the saved three channels."""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from functools import lru_cache
import gzip
import json
from pathlib import Path
from roots import gcd_poly, positive_roots, primitive, sign_at, sturm, variations


def rank_multiset(features):
    return tuple(sorted(rank for _,rank in features if rank))


@lru_cache(maxsize=None)
def difference(gold, other):
    delta=Counter(gold)
    delta.subtract(other)
    delta={r:n for r,n in delta.items() if n}
    if not delta:
        return (), 1
    # Common positive denominator product(k+r); repeated equal ranks are coefficients.
    num=[0]*len(delta)
    for r,n in delta.items():
        term=[n]
        for s in delta:
            if s!=r:
                term=[a+b for a,b in zip([s*x for x in term]+[0],[0]+term)]
        for i,x in enumerate(term):
            num[i]+=x
    p=primitive(num)
    sign=1 if p[-1]>0 else -1
    return tuple(x*sign for x in p), sign


def compare_data(cases):
    uses=defaultdict(Counter)
    permanently_absent=set()
    for i,c in enumerate(cases):
        gold=rank_multiset(c["services"].get(c["label"],[]))
        if not gold:
            permanently_absent.add(i)
            continue
        for service,features in c["services"].items():
            if service==c["label"]:
                continue
            other=rank_multiset(features)
            if other:
                poly,scale=difference(gold,other)
                uses[poly][i,scale]+=1
    return uses,permanently_absent


def merged_roots(uses):
    # All endpoints lie on the same dyadic mesh. Overlap must be justified by
    # a shared root of the exact polynomial GCD, or fail closed.
    groups={}
    for p in uses:
        for lo,hi in positive_roots(p):
            cell=(lo,hi)
            if cell in groups and lo!=hi:
                common=gcd_poly(groups[cell][0],p)
                assert len(common)>1 and variations(sturm(common),lo)-variations(sturm(common),hi)==1
            groups.setdefault(cell,[]).append(p)
    ordered=sorted(groups)
    assert all(a[1]<=b[0] for a,b in zip(ordered,ordered[1:]))
    return ordered,groups


def witness(lo,hi):
    if hi is None:
        return Fraction(lo.numerator//lo.denominator+1)
    if lo==hi:
        # Distinct open isolating boxes may touch at a rational separator.
        return lo
    denom=1
    while True:
        x=Fraction((lo*denom).__floor__()+1,denom)
        if x<hi:
            return x
        denom*=10


def direct(cases,k):
    total=Counter()
    for c in cases:
        scores={s:sum((1/(k+r) for r in rank_multiset(features)),Fraction(0))
                for s,features in c["services"].items()}
        score=scores.get(c["label"],0)
        rank=sum(s>=score for s in scores.values()) if score else len(scores)+10
        total["top1"]+=rank<=1
        total["top3"]+=rank<=3
    return dict(total)


def sweep(cases):
    uses,absent=compare_data(cases)
    cells,roots=merged_roots(uses)
    # Atom 0 is k=0, odd atoms are open intervals, other even atoms are roots.
    cuts=[(Fraction(0),Fraction(0)),*cells]
    samples=[witness(hi,cuts[i+1][0] if i+1<len(cuts) else None)
             for i,(_,hi) in enumerate(cuts)]
    rank=[100000 if i in absent else 1 for i in range(len(cases))]
    at_zero=rank.copy()
    for p,items in uses.items():
        first=next((x for x in p if x),0)
        zero=p[0] if p else 0
        for (i,s),n in items.items():
            rank[i]+=n*(first*s<=0)
            at_zero[i]+=n*(zero*s<=0)
    def hits(ranks):
        return [ranks.count(1),sum(r<=3 for r in ranks)]
    atoms=[hits(at_zero),hits(rank)]
    for j,key in enumerate(cells,1):
        at_root=rank.copy()
        for p in roots[key]:
            left=sign_at(p,samples[j-1])
            right=sign_at(p,samples[j])
            assert left and right
            for (i,s),n in uses[p].items():
                at_root[i]+=n*(1-(left*s<=0))
                rank[i]+=n*((right*s<=0)-(left*s<=0))
        atoms.extend([hits(at_root),hits(rank)])

    def describe(index):
        if index==0:
            return "0"
        if index>len(cells):
            return "+inf"
        cell=cells[index-1]
        lo,hi=cell
        return str(lo) if lo==hi else dict(polynomial_ascending=list(roots[cell][0]),
                                             isolating=[str(lo),str(hi)], approx=float((lo+hi)/2))

    maxima={}
    for column,metric in enumerate(["top1","top3"]):
        best=max(x[column] for x in atoms)
        segments=[]
        for i,row in enumerate(atoms):
            if row[column]!=best:
                continue
            if segments and segments[-1][1]==i-1:
                segments[-1][1]=i
            else:
                segments.append([i,i])
        intervals=[]
        for a,b in segments:
            start_index=a//2
            end_index=(b+1)//2
            if a==b and a%2==0:
                x=cuts[start_index][0] if cuts[start_index][0]==cuts[start_index][1] else None
            else:
                lo=cuts[start_index][1]
                hi=cuts[end_index][0] if end_index<len(cuts) else None
                x=witness(lo,hi)
            item=dict(left=describe(start_index),right=describe(end_index),
                      left_closed=a%2==0,right_closed=b%2==0)
            if x is not None:
                recomputed=direct(cases,x)
                assert recomputed[metric]==best
                item.update(witness=str(x),recomputed=recomputed)
            intervals.append(item)
        maxima[metric]=dict(maximum=best,intervals=intervals)
    # Verify an ordinary parameter value independently from the difference sweep.
    def locate(k):
        for j,(lo,hi) in enumerate(cells,1):
            if k<lo or (lo!=hi and k==lo):
                return 2*j-1
            if lo<=k<=hi and sign_at(roots[lo,hi][0],k)==0:
                return 2*j
            if lo<k<hi:
                raise AssertionError("independent test k falls inside an isolator")
        return len(atoms)-1
    baseline=direct(cases,Fraction(60))
    assert list(baseline.values())==atoms[locate(Fraction(60))]
    assert list(direct(cases,Fraction(0)).values())==atoms[0]
    return dict(profiles=len(cases), label_without_evidence=len(absent),
                comparisons=sum(sum(u.values()) for u in uses.values()), distinct_polynomials=len(uses),
                positive_crossings=len(cells), evaluated_atoms=len(atoms), k60=baseline, maxima=maxima)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data",type=Path)
    args=parser.parse_args()
    cases=[row for p in sorted(args.data.glob("RE[23]-*.json.gz")) for row in json.load(gzip.open(p))]
    assert len({(r["case"],r["offset"]) for r in cases})==len(cases)==720
    result={}
    for name,subset in [("offset0",[c for c in cases if c["offset"]==0]),
                        ("offset60",[c for c in cases if c["offset"]==60]),("both",cases)]:
        result[name]=sweep(subset)
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
