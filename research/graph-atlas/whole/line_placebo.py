"""Finite population control for a mandatory promoted tier with worst ties."""
from math import comb


def ways(n,k):
    return comb(n,k) if 0<=k<=n else 0


def count(scores,pool,targets,k,limit=10):
    """Count subsets of size k giving a hit, without enumerating the subsets."""
    n=len(pool)
    total=comb(n,k)
    if not targets:
        return 0,total
    eligible=pool & targets
    if k<limit:
        # A promoted target always wins. Otherwise only the top unpromoted target matters.
        unmarked=pool-targets
        wins=total-ways(len(unmarked),k)
        top=max(scores[i] for i in targets)
        slack=limit-sum(x>=top for x in scores)
        if slack>=0:
            lower=sum(scores[i]<top for i in unmarked)
            wins+=sum(ways(lower,j)*ways(len(unmarked)-lower,k-j) for j in range(min(k,slack)+1))
    else:
        # Partition by the score of the highest promoted target. Include its entire tie.
        wins=0
        higher=0
        for value in sorted({scores[i] for i in eligible},reverse=True):
            tied=sum(scores[i]==value for i in eligible)
            prefix=sum(scores[i]>=value for i in pool)
            for j in range(1,limit+1):
                subset=ways(prefix-higher,j)-ways(prefix-higher-tied,j)
                wins+=subset*ways(n-prefix,k-j)
            higher+=tied
    assert 0<=wins<=total
    return int(wins),total
