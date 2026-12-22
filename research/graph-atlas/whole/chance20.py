"""Analytic chance and retrieval ceilings, without generating a third ranking."""
import csv
from math import comb,fsum
from pathlib import Path
from statistics import median

ROOT=Path("whole/results/twentieth")


def chance(n,m,k=10):
    if not 0<=m<=n or k<0:
        raise ValueError("population")
    if n==0:
        return 0.
    k=min(n,k)
    total=comb(n,k)
    return (total-comb(n-m,k))/total


def report(rows):
    n=len(rows)
    def numbers(name):
        return [int(r[name]) for r in rows]
    return dict(n=n,median_pool=median(numbers("pool")) if n else "",
        total=sum(numbers("pool")),mapped=sum(x>0 for x in numbers("mapped")),
        declarations=sum(x>0 for x in numbers("declared_targets")),
        before_full_expansion=sum(x>0 for x in numbers("retrieved")),
        survives_hard_limit=sum(x>0 for x in numbers("hard_targets")),
        before_full_pool=sum(numbers("old_pool")),unmatched=sum(numbers("unmatched")),
        expected_top1=fsum(chance(int(r["pool"]),int(r["mapped"]),1) for r in rows) if n else "",
        expected_top10=fsum(chance(int(r["pool"]),int(r["mapped"])) for r in rows) if n else "",
        registered=sum(numbers("registered_hit")),distant=sum(numbers("distant_hit")))


def run():
    assert __debug__
    with (ROOT/"evaluation/cases.csv").open() as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==len({r["issue"] for r in rows})==39
    for r in rows:
        assert int(r["mapped"])<=int(r["gold"])
        assert int(r["hard_targets"])<=int(r["retrieved"])
    groups={"primary":[r for r in rows if int(r["panel"])],
            "strict_audited":[r for r in rows if int(r["primary"]) and int(r["audited"])],
            "all_audited":[r for r in rows if int(r["audited"])],
            "related":[r for r in rows if not int(r["audited"])],
            "all":rows}
    data=[dict(group=name,**report(group)) for name,group in groups.items()]
    with (ROOT/"evaluation/chance.csv").open("w") as out:
        w=csv.DictWriter(out,fieldnames=data[0],lineterminator="\n")
        w.writeheader()
        w.writerows(data)


if __name__=="__main__":
    run()
