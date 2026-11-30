"""Small-degree rational polynomial operations; coefficients in ascending order."""
from fractions import Fraction
from functools import reduce
from math import gcd, lcm


def trim(p):
    p = list(p)
    while p and not p[-1]:
        p.pop()
    return tuple(p)


def primitive(p):
    p = trim(p)
    if not p:
        return ()
    scale = lcm(*(x.denominator for x in p))
    ints = [int(x * scale) for x in p]
    divisor = abs(reduce(gcd, ints))
    return tuple(x // divisor for x in ints)


def derivative(p):
    return tuple(i * p[i] for i in range(1, len(p)))


def divrem(a, b):
    a = list(a)
    q = [0] * max(0, len(a) - len(b) + 1)
    while a and len(a) >= len(b):
        shift = len(a) - len(b)
        x = Fraction(a[-1], b[-1])
        q[shift] = x
        for i, v in enumerate(b):
            a[i + shift] -= x * v
        a = list(trim(a))
    return trim(q), trim(a)


def sturm(p):
    seq = [p, derivative(p)]
    while seq[-1]:
        _, r = divrem(seq[-2], seq[-1])
        seq.append(primitive([-x for x in r]))
    return seq[:-1]


def gcd_poly(a,b):
    while b:
        _, remainder = divrem(a,b)
        a,b = b,primitive(remainder)
    return a


def sign_at(p, x):
    # Evaluate sign(P(a/b) * b**degree) using integers only.
    a,b = x.numerator,x.denominator
    v=0
    power=1
    for coefficient in reversed(p):
        v=v*a+coefficient*power
        power*=b
    return (v>0)-(v<0)


def variations(seq,x):
    signs = [s for q in seq if (s := sign_at(q,x))]
    return sum(a!=b for a,b in zip(signs,signs[1:]))


def positive_roots(p, bits=35):
    """Return disjoint rational intervals, or points, containing every positive root."""
    while p and not p[0]:
        p=p[1:]
    if len(p)<2 or min(p)>=0 or max(p)<=0:
        return []
    common=gcd_poly(p,derivative(p))
    q,rem=divrem(p,common)
    assert not rem
    q=primitive(q)
    seq=sturm(q)
    # Strict integer Cauchy bound, rounded up to power of two for dyadic cells.
    bound=2+max(abs(x)//abs(q[-1]) for x in q[:-1])
    hi=Fraction(1 << bound.bit_length())
    lo=Fraction(0)
    ans=[]
    precision=Fraction(1,1<<bits)
    def split(lo,hi,low_var,high_var):
        # Sturm counts (lo, hi]; the left endpoint is excluded.
        count=low_var-high_var
        if not count:
            return
        if count==1 and sign_at(q,hi)==0:
            ans.append((hi,hi))
            return
        if count==1 and hi-lo<=precision and sign_at(q,lo)!=0:
            ans.append((lo,hi))
            return
        mid=(lo+hi)/2
        mid_var=variations(seq,mid)
        split(lo,mid,low_var,mid_var)
        split(mid,hi,mid_var,high_var)
    split(lo,hi,variations(seq,lo),variations(seq,hi))
    return ans
