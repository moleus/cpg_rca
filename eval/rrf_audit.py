"""Parameter sensitivity and duplicate-vote controls on the identical service lists."""
import argparse
from collections import Counter, defaultdict
from itertools import product
import json
from pathlib import Path
import random

import numpy as np

from .runtime_fusion import load_data, SOURCES


K_VALUES = (0, 1, 5, 10, 30, 60, 100, 1000)
WEIGHTS = tuple(w for w in product(range(3), repeat=3) if max(w) and
                (1 in w or max(w) == 1))
EQUAL = (1, 1, 1)


def evaluate(row):
    # Recover integer ranks from the reciprocal positions used in the original experiment.
    votes = [[round(1 / p) if p else None for p in vector[1::2]] for vector in row["x"]]
    result = {}
    for k in K_VALUES:
        # All weights are integers. Convert fractions into exact integer units once.
        from math import lcm
        den = lcm(*(k + r for ranks in votes for r in ranks if r))
        units = [[den // (k + r) if r else 0 for r in ranks] for ranks in votes]
        for weights in WEIGHTS:
            totals = [sum(a*b for a,b in zip(w,weights)) for w in units]
            gold = totals[row["services"].index(row["label"])] if row["label"] in row["services"] else 0
            result[k,weights] = sum(v>=gold for v in totals) if gold else None
    return result


def success(rank):
    return int(rank == 1)


def pair(rows, model, base):
    counts = Counter()
    grouped = defaultdict(lambda: defaultdict(list))
    for row in rows:
        a,b = (success(obj[row["case"]]) for obj in (model,base))
        counts[a,b] += 1
        grouped[row["dataset"]][row["fault"],row["label"]].append(a-b)
    rng = random.Random(20261201)
    groups = [list(g.values()) for g in grouped.values()]
    samples = []
    for _ in range(4000):
        s = [d for blocks in groups for group in rng.choices(blocks,k=len(blocks)) for d in group]
        samples.append(100*sum(s)/len(s))
    return dict(gained=counts[1,0],lost=counts[0,1],both_correct=counts[1,1],
                both_missed=counts[0,0],delta_pp=100*(counts[1,0]-counts[0,1])/len(rows),
                interval_pp=np.percentile(samples,[2.5,97.5]).tolist())


def summary(pred):
    return dict(first=sum(r==1 for r in pred.values()),
                top3=sum(r is not None and r<=3 for r in pred.values()))


def choose(train, outcomes, grid):
    return max(grid,key=lambda entry:sum(outcomes[r["case"]][entry]==1 for r in train))


def audit(rows):
    outcomes={r["case"]:evaluate(r) for r in rows}
    keys=sorted(next(iter(outcomes.values())))
    predictions={str(k):{c:d[k,EQUAL] for c,d in outcomes.items()} for k in K_VALUES}
    for i,channel in enumerate(SOURCES):
        duplicate=tuple(2 if j==i else 1 for j in range(3))
        predictions["duplicate_"+channel]={c:d[60,duplicate] for c,d in outcomes.items()}
    predictions["metrics"]={r["case"]:r["fixed"]["metrics"] for r in rows}
    for row in rows:
        assert outcomes[row["case"]][60,(1,0,0)] == row["fixed"]["metrics"]
        assert predictions["60"][row["case"]] == row["fixed"]["rrf"]
    choices={}
    for system in sorted({r["system"] for r in rows}):
        train=[r for r in rows if r["system"]!=system]
        test=[r for r in rows if r["system"]==system]
        choices[system]={}
        for name,grid in (("tuned_k",[(k,EQUAL) for k in K_VALUES]),("tuned_k_weights",keys)):
            key=choose(train,outcomes,grid)
            choices[system][name]=key
            pred=predictions.setdefault(name,{})
            pred.update({r["case"]:outcomes[r["case"]][key] for r in test})
    hindsight=choose(rows,outcomes,keys)
    return dict(n=len(rows),settings=len(keys),summary={k:summary(v) for k,v in predictions.items()},
                choices=choices,full_sample_best=dict(setting=hindsight,first=sum(d[hindsight]==1 for d in outcomes.values())),
                paired_to_60={k:pair(rows,v,predictions["60"]) for k,v in predictions.items() if k!="60"},
                paired_to_metrics=pair(rows,predictions["tuned_k_weights"],predictions["metrics"]),
                by_system={s:{k:summary({r["case"]:pred[r["case"]] for r in rows if r["system"]==s})
                              for k,pred in predictions.items()} for s in choices})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    reports={}
    for offset in (0,60):
        report=audit(load_data(args.inputs,offset))
        reports[str(offset)]=report
        print("RCA_RRF_AUDIT",json.dumps(dict(offset=offset,**report)),flush=True)
    args.output.write_text(json.dumps(reports,indent=2))


if __name__=="__main__":
    main()
