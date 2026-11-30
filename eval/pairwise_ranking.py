"""Nonlinear and pairwise rankers over the identical six telemetry features."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import json
import random

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits

from .runtime_fusion import load_data
from .rrf_audit import pair, summary


def train_arrays(rows, mode, shuffle=False):
    rng=random.Random(261201)
    x=[]
    y=[]
    weights=[]
    for r in rows:
        n=len(r["services"])
        if not n:
            continue
        label=r["label"]
        if shuffle and label in r["services"]:
            label=rng.choice(r["services"])
        mask=[s==label for s in r["services"]]
        counts=Counter(mask)
        if mode=="point":
            x.extend(r["x"])
            y.extend(mask)
            weights.extend(1/(len(counts)*counts[b]) for b in mask)
        elif label in r["services"] and n>1:
            target=r["x"][r["services"].index(label)]
            for idx,positive in enumerate(mask):
                if not positive:
                    delta=target-r["x"][idx]
                    x.extend((delta,-delta))
                    y.extend((True,False))
                    weights.extend((.5/(n-1),)*2)
    return np.array(x),np.array(y),np.array(weights)


def get_model(family):
    if family=="linear":
        return LogisticRegression(C=1,random_state=0,max_iter=500)
    return HistGradientBoostingClassifier(max_iter=80,max_leaf_nodes=7,min_samples_leaf=15,
                                          learning_rate=.08,l2_regularization=.25,
                                          early_stopping=False,random_state=0)


def predict(model,row,mode):
    services=row["services"]
    if row["label"] not in services:
        return None
    n=len(services)
    if n==1:
        return 1
    x=row["x"]
    if mode=="point":
        scores=model.predict_proba(x)[:,1]
    else:
        # Antisymmetrize P(i beats j), then average over every opponent in this case.
        delta=x[:,None,:]-x[None,:,:]
        p=model.predict_proba(delta.reshape(n*n,-1))[:,1].reshape(n,n)
        scores=np.mean(.5*(p+1-p.T),axis=1)
    # Strict tie handling even when summation order differs on identical input vectors.
    scores=np.round(scores,12)
    return int(sum(scores>=scores[services.index(row["label"])]))


def fit_fold(train,test,mode,family,shuffle):
    x,y,w=train_arrays(train,mode,shuffle)
    model=get_model(family)
    model.fit(x,y,sample_weight=w)
    return {r["case"]:predict(model,r,mode) for r in test}


def study(rows,key):
    all_predictions=defaultdict(dict)
    keys=("system","suite") if key=="joint" else (key,)
    folds=sorted({tuple(r[k] for k in keys) for r in rows})
    for held in folds:
        train=[r for r in rows if all(r[k]!=v for k,v in zip(keys,held))]
        test=[r for r in rows if all(r[k]==v for k,v in zip(keys,held))]
        for mode,family,shuffle in (("point","linear",False),("point","tree",False),
                                    ("pairs","linear",False),("pairs","tree",False),
                                    ("pairs","tree",True)):
            name=mode+"_"+family+("_label_control" if shuffle else "")
            all_predictions[name].update(fit_fold(train,test,mode,family,shuffle))
        # Same pair learner, removing entire channels or preserving only rank positions.
        for name,cols in (("metrics_only",(0,1)),("no_trace",(0,1,2,3)),("ranks_only",(1,3,5))):
            projected=lambda cases:[{**r,"x":r["x"][:,cols]} for r in cases]
            all_predictions["pairs_tree_"+name].update(
                fit_fold(projected(train),projected(test),"pairs","tree",False))
    metrics={r["case"]:r["fixed"]["metrics"] for r in rows}
    return dict(n=len(rows),baseline=summary(metrics),
                methods={m:summary(v) for m,v in all_predictions.items()},
                pairs={m:pair(rows,v,metrics) for m,v in all_predictions.items()},
                by_system={s:{m:summary({r["case"]:v[r["case"]] for r in rows if r["system"]==s})
                              for m,v in all_predictions.items()} for s in sorted({r["system"] for r in rows})})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    reports={}
    with threadpool_limits(limits=1):
        for offset in (0,60):
            rows=load_data(args.inputs,offset)
            for key in ("system","suite","joint"):
                report=study(rows,key)
                reports[f"{offset}/{key}"]=report
                print("RCA_PAIRWISE",json.dumps(dict(offset=offset,protocol=key,**report)),flush=True)
    args.output.write_text(json.dumps(reports,indent=2))


if __name__=="__main__":
    main()
