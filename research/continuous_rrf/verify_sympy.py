"""Independently verify positive root isolators with SymPy; rescore every open interval."""
import gzip
import json
from argparse import ArgumentParser
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

from sympy import Poly, Rational, symbols, ZZ
from certificate import compare_data, merged_roots, witness

X = symbols("x")


def sample_scores(cases, cells):
    # Independent selector and score implementation. A candidate with sorted ranks
    # r_i has score proportional to sum 1/(a + b*r_i) at k=a/b (same factor b).
    rows=[]
    for case in cases:
        candidates={key:tuple(sorted(f[1] for f in values if f[1]))
                    for key,values in case["services"].items()}
        gold=candidates.pop(case["label"],())
        rows.append((case["offset"],gold,list(candidates.values())))
    endpoints=[(Fraction(0),Fraction(0)),*cells]
    samples=[Fraction(0),*(witness(right,endpoints[i+1][0] if i+1<len(endpoints) else None)
                             for i,(_,right) in enumerate(endpoints))]
    maximum={key:[0,0] for key in ["offset0","offset60","both"]}
    unique_terms={key for _,gold,others in rows for key in [gold,*others]}
    for k in samples:
        a,b=k.as_integer_ratio()
        fractions={}
        for terms in unique_terms:
            num,den=0,1
            for r in terms:
                n=a+b*r
                num,den=num*n+den,den*n
            fractions[terms]=(num,den)
        hits={0:[0,0],60:[0,0]}
        for offset,gold,others in rows:
            if not gold:
                continue
            g,h=fractions[gold]
            rank=1
            for other in others:
                p,q=fractions[other]
                if p*h>=g*q:
                    rank+=1
                    if rank>3:
                        break
            hits[offset][0]+=rank==1
            hits[offset][1]+=rank<=3
        for key,values in [("offset0",hits[0]),("offset60",hits[60]),
                           ("both",[x+y for x,y in zip(hits[0],hits[60])])]:
            maximum[key]=[max(x,y) for x,y in zip(maximum[key],values)]
    return maximum,len(samples)


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("data",type=Path)
    args=parser.parse_args()
    checksums=json.loads(Path(__file__).with_name("input-sha256.json").read_text())
    cases=[]
    for name,digest in checksums.items():
        path=args.data/(name+".json.gz")
        assert sha256(path.read_bytes()).hexdigest()==digest
        cases.extend(json.load(gzip.open(path)))
    uses,_=compare_data(cases)
    cells,roots=merged_roots(uses)
    expected={p:[] for p in uses}
    for cell,lst in roots.items():
        for p in lst:
            expected[p].append(cell)
    checked=0
    for p,seeds in expected.items():
        if not p:
            continue
        poly=Poly.from_list(list(reversed(p)),gens=X,domain=ZZ)
        intervals=poly.intervals(inf=0,eps=Rational(1,2**45))
        found=[(Fraction(int(lo.p),int(lo.q)),Fraction(int(hi.p),int(hi.q)))
               for ((lo,hi),_) in intervals if hi>0]
        assert len(found)==len(seeds),(p,seeds,found)
        for (lo,hi),(a,b) in zip(sorted(seeds),found):
            assert max(lo,a)<=min(hi,b),(p,(lo,hi),(a,b))
        checked+=1
    best,nsamples=sample_scores(cases,cells)
    report=json.loads(Path(__file__).with_name("results.json").read_text())
    for name,counts in best.items():
        assert counts==[report[name]["maxima"][metric]["maximum"] for metric in ("top1","top3")]
    print(json.dumps({"sympy_polynomials":checked,"positive_distinct_roots":len(cells),
                      "direct_exact_samples":nsamples,"maxima":best}))


if __name__=="__main__":
    main()
