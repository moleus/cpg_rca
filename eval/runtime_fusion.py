"""Cross-system and cross-suite service ranking on stored, timestamped feature files."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
from fractions import Fraction
from math import fsum
import json
import random

import numpy as np
from sklearn.linear_model import LogisticRegression

SOURCES = ("metrics", "logs", "traces")


def positive(scores):
    return {s:float(v) for s,v in scores.items() if v>0 and np.isfinite(v)}


def features(sources):
    services = sorted(set().union(*(s.keys() for s in sources)))
    columns = []
    for source in sources:
        maximum = max(source.values(), default=0)
        ranks = {s:1+sum(v>score for v in source.values()) for s,score in source.items()}
        columns.extend(([source.get(s,0)/maximum if maximum else 0 for s in services],
                        [1/ranks[s] if s in ranks else 0 for s in services]))
    return services, np.array(columns, dtype=float).T


def rank_fusion(sources):
    totals = defaultdict(Fraction)
    for channel in sources:
        for service,value in channel.items():
            rank = 1 + sum(other > value for other in channel.values())
            totals[service] += Fraction(1,60+rank)
    return dict(totals)


def inspect_frontier(sources, band):
    """Prioritize metric leaders; use secondary signals only inside the leading band."""
    primary, *secondary = sources
    services = set().union(*(s.keys() for s in sources))
    if not primary:
        return rank_fusion(secondary)
    highest = max(primary.values())
    extras = rank_fusion(secondary)
    order = {}
    for service in services:
        metric = primary.get(service,0)
        if metric>0 and metric>=highest-band:
            order[service]=(2,extras.get(service,0),metric)
        else:
            order[service]=(1,metric,extras.get(service,0))
    # Preserve ties when mapping lexicographic evidence to an ordinary score.
    distinct = {v:i+1 for i,v in enumerate(sorted(set(order.values())))}
    return {s:distinct[v] for s,v in order.items()}


def ranks(scores, label):
    value=scores.get(label,0)
    return int(sum(v>=value for v in scores.values())) if value>0 else None


def load_data(root, offset):
    rows = []
    for metrics_path in sorted(root.glob("metric-RE[23]-*/*.json")):
        metric_report = json.loads(metrics_path.read_text())
        ds = metric_report["dataset"]
        logs = json.loads((root / f"log-{ds}" / "log-transfer.json").read_text())
        traces_path = root / f"trace-{ds}" / "trace-report.json"
        traces = json.loads(traces_path.read_text()) if traces_path.exists() else None
        if bool(traces) != (ds[-2:] in ("OB","TT")):
            raise ValueError(f"Trace artifact coverage mismatch for {ds}")
        for obj in [logs] + ([traces] if traces else []):
            if obj["revision"] != metric_report["revision"] or obj["dataset"] != ds:
                raise ValueError("Artifact revision or dataset mismatch")
        log_scores = {r["case"]:r for r in logs["cases"]}
        trace_scores = {r["case"]:r for r in traces["cases"] if r["offset"]==offset} if traces else {}
        for r in metric_report["rows"]:
            if r["offset"] != offset:
                continue
            case, label = r["case"],r["label"]
            log = log_scores.get(case)
            trace = trace_scores.get(case)
            if not log and case not in logs["missing"]:
                raise ValueError(f"Missing log observation {case}")
            if traces and not trace:
                raise ValueError(f"Missing trace observation {case}")
            if (log and log["label"]!=label) or (trace and trace["label"]!=label):
                raise ValueError(f"Misaligned labels {case}")
            sources = [positive(r["scores"]["top3_mean_ks"]),
                       positive(log["windows"][str(offset)]["scores"]["mix"]) if log else {},
                       positive(trace["scores"]["self_duration"]) if trace else {}]
            services,x = features(sources)
            fixed = dict(zip(SOURCES,sources))
            fixed["sum"] = {s:fsum(observation[::2]) for s,observation in zip(services,x)}
            fixed["rrf"] = rank_fusion(sources)
            for band in (0.,.05,.10,.25):
                fixed[f"frontier_{band:.2f}"] = inspect_frontier(sources,band)
            rows.append(dict(case=case,label=label,dataset=ds,system=ds.split("-")[1],
                             suite=ds.split("-")[0],fault=r["fault"],services=services,
                             x=x, fixed={k:ranks(v,label) for k,v in fixed.items()}))
    if len(rows)!=360 or len({r["case"] for r in rows})!=360:
        raise ValueError(f"Expected all 360 cases, got {len(rows)}")
    return rows


def fit(train):
    x,y,weights = [],[],[]
    for r in train:
        binary = np.array([s==r["label"] for s in r["services"]])
        if not binary.size:
            continue
        x.extend(r["x"])
        y.extend(binary)
        classes,counts=np.unique(binary,return_counts=True)
        for t in binary:
            weights.append(1 / (len(classes)*counts[classes==t][0]))
    model = LogisticRegression(C=1, max_iter=500,random_state=0)
    return model.fit(x,y,sample_weight=weights)


def assess(rows, protocol):
    outputs = {}
    groups = sorted({(r["system"],r["suite"]) for r in rows})
    for system,suite in groups:
        train = [r for r in rows if (protocol=="suite" or r["system"]!=system)
                 and (protocol=="system" or r["suite"]!=suite)]
        test = [r for r in rows if r["system"]==system and r["suite"]==suite]
        best = max(SOURCES, key=lambda source:sum(r["fixed"][source]==1 for r in train))
        bands = [f"frontier_{b:.2f}" for b in (0.,.05,.10,.25)]
        best_band=max(bands,key=lambda m:sum(r["fixed"][m]==1 for r in train))
        model=fit(train)
        for r in test:
            values = model.decision_function(r["x"]) if len(r["services"]) else []
            # A learned logit may be negative for every service. Rank all retrieved
            # candidates using logits directly, keeping unretrieved targets missing.
            scores=dict(zip(r["services"],values))
            rank=(int(sum(v>=scores[r["label"]] for v in values))
                  if r["label"] in scores else None)
            outputs[r["case"]] = {**r["fixed"],"learned":rank,"train_best":r["fixed"][best],
                                  "chosen_single":best,"frontier_train":r["fixed"][best_band],"chosen_band":best_band}
    return outputs


def summarize(example, outputs):
    return {m:{"first":sum(outputs[r["case"]][m]==1 for r in example),
               "top3":sum(0<(outputs[r["case"]][m] or 0)<=3 for r in example),
               "found":sum(outputs[r["case"]][m] is not None for r in example)}
            for m in (*SOURCES,"rrf","sum","learned","train_best","frontier_train",
                      *(f"frontier_{b:.2f}" for b in (0.,.05,.10,.25)))}


def paired_interval(rows, outputs):
    rng = random.Random(261201)
    groups=defaultdict(lambda:defaultdict(list))
    for r in rows:
        a=outputs[r["case"]]
        groups[r["dataset"]][r["label"],r["fault"]].append(int(a["learned"]==1)-int(a["train_best"]==1))
    by_dataset = [list(g.values()) for g in groups.values()]
    samples=[]
    for _ in range(3000):
        diffs=[v for blocks in by_dataset for group in rng.choices(blocks,k=len(blocks)) for v in group]
        samples.append(sum(diffs)/len(diffs))
    return np.percentile(samples,[2.5,97.5]).tolist()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifacts",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    results={}
    for offset in (0,60):
        rows=load_data(args.artifacts,offset)
        for protocol in ("system","suite","joint"):
            outputs=assess(rows,protocol)
            by_dataset={ds:summarize([r for r in rows if r["dataset"]==ds],outputs)
                        for ds in sorted({r["dataset"] for r in rows})}
            summary=summarize(rows,outputs)
            interval=paired_interval(rows,outputs)
            results[f"{offset}/{protocol}"]=dict(summary=summary,by_dataset=by_dataset,
                                                 paired_ci_fraction=interval,case_ranks=outputs)
            print("RCA_FUSION_RESULT",json.dumps(dict(offset=offset,protocol=protocol,summary=summary,
                                                      paired_ci=interval,by_dataset=by_dataset)))
    args.output.write_text(json.dumps(results,indent=2))


if __name__=="__main__":
    main()
