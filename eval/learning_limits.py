"""Measure observability ceilings, training curves and regularization on held-out systems."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import random

import numpy as np
from sklearn.linear_model import LogisticRegression

from .rrf_audit import pair, summary
from .runtime_fusion import load_data, SOURCES


REGULARIZATION = (0.01, 0.1, 1, 10, 100)
FEATURES = {"all": tuple(range(6)), "sizes": (0, 2, 4), "positions": (1, 3, 5),
            "metrics": (0, 1), "logs": (2, 3), "traces": (4, 5)}


def fit_cases(train,test,cols,c):
    vectors,classes,weights=[],[],[]
    for row in train:
        y=np.array([s==row["label"] for s in row["services"]],dtype=int)
        if not len(y):
            continue
        vectors.extend(row["x"][:,cols])
        unique,counts=np.unique(y,return_counts=True)
        counts=dict(zip(unique,counts))
        weights.extend(1/(len(unique)*counts[t]) for t in y)
        classes.extend(y)
    model=LogisticRegression(C=c,max_iter=800,random_state=0)
    model.fit(vectors,classes,sample_weight=weights)
    predictions={}
    for r in test:
        if r["label"] not in r["services"]:
            predictions[r["case"]]=None
            continue
        scores=model.decision_function(r["x"][:,cols])
        predictions[r["case"]]=int(sum(scores>=scores[r["services"].index(r["label"])]))
    return predictions


def limits(rows,columns):
    counts=Counter()
    for r in rows:
        counts["cases"]+=1
        if r["label"] not in r["services"]:
            counts["absent"]+=1
            continue
        mat=r["x"][:,columns]
        idx=r["services"].index(r["label"])
        equals=int((mat==mat[idx]).all(axis=1).sum()-1)
        dominators=int((mat>=mat[idx]).all(axis=1).sum()-1)
        counts["identical_competitor"]+=equals>0
        counts["dominating_competitor"]+=dominators>0
        counts["upper_bound_first"]+=dominators==0
        counts["upper_bound_top3"]+=dominators<3
    return dict(counts)


def training_sample(rows,fraction,seed):
    blocks=defaultdict(lambda:defaultdict(list))
    for r in rows:
        blocks[r["dataset"]][r["label"],r["fault"]].append(r)
    rng=random.Random(seed)
    selected=[]
    for dataset,g in sorted(blocks.items()):
        keys=sorted(g)
        rng.shuffle(keys)
        for key in keys[:max(1,round(fraction*len(keys)))]:
            selected.extend(g[key])
    return selected


def audit(rows):
    systems=sorted({r["system"] for r in rows})
    baseline={r["case"]:r["fixed"]["metrics"] for r in rows}
    learned=defaultdict(dict)
    choices={}
    learning=defaultdict(lambda:defaultdict(dict))
    for system in systems:
        train=[r for r in rows if r["system"]!=system]
        test=[r for r in rows if r["system"]==system]
        grid={}
        for name in ("all","positions","sizes","metrics"):
            for c in REGULARIZATION:
                # The two inner validation systems are disjoint from the outer one.
                validated={}
                for inner in sorted(set(systems)-{system}):
                    validated.update(fit_cases([r for r in train if r["system"]!=inner],
                                               [r for r in train if r["system"]==inner],FEATURES[name],c))
                grid[name,c]=summary(validated)["first"]
        best=max(grid,key=grid.get)
        choices[system]=dict(features=best[0],C=best[1],inner_first=grid[best],inner_n=len(train))
        learned["nested"].update(fit_cases(train,test,FEATURES[best[0]],best[1]))
        for name,cols in FEATURES.items():
            learned[name].update(fit_cases(train,test,cols,1))
        for c in REGULARIZATION:
            learned[f"C={c}"].update(fit_cases(train,test,FEATURES["all"],c))
        for fraction in (0.125,0.25,0.5,1.0):
            for seed in range(8 if fraction<1 else 1):
                subset=training_sample(train,fraction,100*seed+17)
                learning[fraction][seed].update(fit_cases(subset,test,FEATURES["all"],1))
    return dict(n=len(rows),metrics=summary(baseline),scores={k:summary(v) for k,v in learned.items()},
                nested_choice=choices,nested_vs_metrics=pair(rows,learned["nested"],baseline),
                bounds={k:limits(rows,cols) for k,cols in FEATURES.items()},
                curves={frac:[summary(pred)["first"] for pred in seeds.values()] for frac,seeds in learning.items()})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    reports={}
    for offset in (0,60):
        report=audit(load_data(args.inputs,offset))
        reports[str(offset)]=report
        print("RCA_LEARNING_LIMIT",json.dumps(dict(offset=offset,**report)),flush=True)
    args.output.write_text(json.dumps(reports,indent=2))


if __name__=="__main__":
    main()
