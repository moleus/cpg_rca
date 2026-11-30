"""When should the fixed sum ranker name one service, show a list, or abstain?"""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import numpy as np
from sklearn.linear_model import LogisticRegression

from eval.runtime_fusion import load_data


def describe(row):
    x = row["x"][:,::2]
    score = x.sum(axis=1)
    if len(score)==0:
        return {"features":[0]*4, "scores":score, "unique":False}
    descending=np.sort(score)[::-1]
    leader=int(np.argmax(score))
    margin=float(descending[0]-(descending[1] if len(descending)>1 else 0))
    n_src=int((x.max(axis=0)>0).sum())
    n_agree=int(((x[leader]==1)&((x==1).sum(axis=0)==1)).sum())
    return {"features":[margin/max(descending[0],1e-12),n_agree/3,n_src/3,math.log1p(len(score))],
            "scores":score,"unique":bool(margin>0)}


def fit_confidence(train):
    y=np.array([r["fixed"]["sum"]==1 for r in train])
    if len(set(y))==1:
        return None,float(y[0])
    model=LogisticRegression(C=1.,max_iter=400).fit([r["details"]["features"] for r in train],y)
    return model,float(y.mean())


def summarize(predictions):
    n=len(predictions)
    accepted=[r for r in predictions if r["single"]]
    brier=sum((r["confidence"]-r["correct"])**2 for r in predictions)/n
    base_brier=sum((r["prior"]-r["correct"])**2 for r in predictions)/n
    bins=[]
    for i in range(5):
        bucket=[r for r in predictions if min(int(r["confidence"]*5),4)==i]
        if bucket:
            bins.append(dict(lower=i/5,n=len(bucket),mean_prediction=sum(r["confidence"] for r in bucket)/len(bucket),
                             empirical=sum(r["correct"] for r in bucket)/len(bucket)))
    return {"cases":n,"one_service_recommended":len(accepted),"correct_recommended":sum(r["correct"] for r in accepted),
            "correct_always_first":sum(r["correct"] for r in predictions),"brier":brier,
            "prior_brier":base_brier,"bins":bins,"covered_by_list":sum(r["covered"] for r in predictions),
            "mean_list_size":sum(r["size"] for r in predictions)/n,
            "over_5":sum(r["size"]>5 for r in predictions),"unretrieved_target":sum(r["missing"] for r in predictions)}


def evaluate(rows):
    results=[]
    for system in sorted({r["system"] for r in rows}):
        train=[r for r in rows if r["system"]!=system]
        test=[r for r in rows if r["system"]==system]
        classifier,prior=fit_confidence(train)
        # Fixed ranker, independent of calibration labels; missing = infinite rank.
        obs=sorted(r["fixed"]["sum"] or math.inf for r in train)
        pos=math.ceil((len(train)+1)*.9)
        budget=obs[pos-1] if pos<=len(obs) else math.inf
        for r in test:
            d=r["details"]
            p=float(classifier.predict_proba([d["features"]])[0,1]) if classifier else prior
            if not d["unique"]:
                p=0.
            scores=d["scores"]
            # Keep all services tied at the last budget position.
            if budget>=len(scores): size=len(scores)
            else:
                cutoff=np.sort(scores)[::-1][budget-1]
                size=int((scores>=cutoff).sum())
            target=r["fixed"]["sum"]
            results.append(dict(case=r["case"],dataset=r["dataset"],correct=target==1,confidence=p,prior=prior,
                                single=p>=.80 and d["unique"],size=size,covered=target is not None and target<=size,
                                missing=target is None,k=None if not math.isfinite(budget) else budget))
    return results


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifacts",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    output={}
    for offset in (0,60):
        rows=load_data(args.artifacts,offset)
        for row in rows:
            row["details"]=describe(row)
        predicted=evaluate(rows)
        by_ds={ds:summarize([r for r in predicted if r["dataset"]==ds])
               for ds in sorted({r["dataset"] for r in predicted})}
        output[offset]={"summary":summarize(predicted),"per_dataset":by_ds,"predictions":predicted}
        # Small enough to archive without relying on third-party storage of binaries.
        print("RCA_BUDGET_RESULT",json.dumps({"offset":offset,"summary":output[offset]["summary"],
                                              "per_dataset":by_ds}))
    args.output.write_text(json.dumps(output,indent=2))


if __name__=="__main__":
    main()
