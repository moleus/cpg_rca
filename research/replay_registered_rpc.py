"""Measure registered endpoints from saved FLOW against labeled service incidents."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from itertools import permutations
import json
from pathlib import Path
from random import Random
import subprocess

from eval.rca_flow_projection import graph_scores, project
from eval.rca_rank import SIGNALS, fuse, log_scores, profiles, rank_bounds
from eval.rca_rank_benchmark import load_windows
from eval.rca_registered_rpc import registrations


def download(url, path):
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["curl","-fsSL","--retry","4","--retry-all-errors","--max-time","180",
                        url,"-o",str(path)+".part"],check=True)
        Path(str(path)+".part").replace(path)
    return path


def input_cases(root, suite, base):
    if base:
        import pyarrow.parquet as pq
        rows=pq.read_table(download(base+"/cases.parquet",root/"cases.parquet")).to_pylist()
    else:
        with (root/"cases.csv").open(newline="") as stream:
            rows=list(csv.DictReader(stream))
    eligible=[r for r in rows if r["dataset"]==suite]
    if not eligible:
        raise ValueError(f"No cases in {suite}")
    available=[r for r in eligible if str(r["has_logs"]).lower()=="true"]
    if base:
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda r: download(base+"/"+r["case"]+"/logs.parquet",
                          root/r["case"]/"logs.parquet"),available))
    return eligible, available


def accumulate(counter, scores, target):
    bound=rank_bounds(scores,target)
    counter["cases"]+=1
    counter["reciprocal_rank_sum"]+=1/bound[1] if bound else 0
    counter["has_votes"]+=bool(scores)
    counter["gold_retrieved"]+=bound is not None
    for k in (1,3,5):
        counter[f"top{k}"]+=bool(bound and bound[1]<=k)


def run(artifacts, data, suite, base, cpg_root=None):
    reg=registrations(artifacts,cpg_root)
    flow_only=project(artifacts,registry=registrations(artifacts)) if cpg_root else None
    legacy=project(artifacts)
    strict=project(artifacts,registry=reg)
    fsm=project(artifacts,registry=reg,require_fsm=True)
    names=sorted({target for s in strict.values() for target in s["targets"]})
    # All derangements of the actual provider set in this artifact (five providers).
    if len(names) <= 7:
        orders=[p for p in permutations(names) if p and all(a!=b for a,b in zip(names,p))]
    else:
        rng=Random(42)
        orders=set()
        while len(orders)<128:
            p=tuple(rng.sample(names,len(names)))
            if all(a!=b for a,b in zip(names,p)):
                orders.add(p)
        orders=sorted(orders)
    shuffles=[dict(zip(names,p)) for p in orders]
    cases,observed=input_cases(data,suite,base)
    counters=defaultdict(Counter)
    strata=defaultdict(Counter)
    ceilings=defaultdict(Counter)
    nulls=defaultdict(lambda:[Counter() for _ in shuffles])
    frequency=Counter(c["root_cause_service"] for c in observed)
    for case in observed:
        target=case["root_cause_service"]
        prior=frequency.copy()
        prior[target]-=1
        for offset in (-60,0,60):
            before,after=load_windows(data/case["case"]/"logs.parquet",int(case["inject_time"])+offset)
            raw=log_scores(profiles(before,after))
            channels=[raw[k] for k in SIGNALS]
            flat,scoped,_=graph_scores(strict,before,after)
            old=graph_scores(legacy,before,after)[1]
            checked=graph_scores(fsm,before,after)[1]
            scores={"logs":fuse(channels),"registered_dependency_only":flat,"registered_scoped_only":scoped,
                    "logs_plus_other_case_label_frequencies":fuse([*channels,prior]),
                    "legacy_name_join":fuse([*channels,old]),"registered_all_targets":fuse([*channels,flat]),
                    "registered_scoped":fuse([*channels,scoped]),"registered_scoped_fsm":fuse([*channels,checked])}
            all_votes=[*channels,scoped]
            keys=set().union(*(c.keys() for c in all_votes))
            gold=[c.get(target,0) for c in all_votes]
            if not any(gold):
                ceilings[offset]["no_positive_vote"]+=1
            elif any(s!=target and all(c.get(s,0)>=v for c,v in zip(all_votes,gold)) for s in keys):
                ceilings[offset]["componentwise_dominated_or_tied"]+=1
            if flow_only is not None:
                votes=graph_scores(flow_only,before,after)[1]
                scores["flow_only_scoped"]=fuse([*channels,votes])
            for method,values in scores.items():
                accumulate(counters[offset,method],values,target)
                if offset==0 and method in ("logs","registered_scoped_only","registered_scoped","flow_only_scoped"):
                    accumulate(strata[method,target],values,target)
            for shuffled,counts in zip(shuffles,nulls[offset]):
                wrong={shuffled[t]:v for t,v in scoped.items()}
                accumulate(counts,fuse([*channels,wrong]),target)
    stages={}
    for title,catalog in [("legacy",legacy),("registered",strict),("paired_fsm",fsm)]:
        stages[title]={"edges":sum(len(g["targets"]) for g in catalog.values()),
                       "anchors":sum(len(g["anchors"]) for g in catalog.values()),
                       "targets":sorted({v for g in catalog.values() for v in g["targets"]})}
    result={"suite":suite,"eligible":len(cases),"with_logs":len(observed),
            "flow_files":len(list(artifacts.glob("*/*.flow.json"))),"fsm_files":len(list(artifacts.glob("*/*.fsm.json"))),
            "owners":{c:sorted(owners) for c,owners in sorted(reg.items())},"stages":stages,"offsets":{}}
    result["by_label_at_zero"]={f"{m}/{target}":dict(c) for (m,target),c in sorted(strata.items())}
    for stratum in result["by_label_at_zero"].values():
        stratum["mrr"]=stratum.pop("reciprocal_rank_sum")/stratum["cases"]
    for offset in sorted(nulls):
        methods={m:dict(c) for (o,m),c in counters.items() if o==offset}
        for method in methods.values():
            method["mrr"]=method.pop("reciprocal_rank_sum")/method["cases"]
        controls={}
        for metric in ("top1","top3","top5"):
            values=[c[metric] for c in nulls[offset]]
            if values:
                controls[metric]={"min":min(values),"max":max(values),"mean":sum(values)/len(values),
                                  "at_least_observed":sum(x>=methods["registered_scoped"][metric] for x in values)}
        ceiling=ceilings[offset]
        ceiling["single_winner_upper_bound"]=len(observed)-sum(ceiling.values())
        result["offsets"][offset]={"componentwise_ceiling":dict(ceiling),"methods":methods,"derangements":len(shuffles),"negative_control":controls}
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifacts",type=Path)
    parser.add_argument("data",type=Path)
    parser.add_argument("suite",help="label for selecting a benchmark cohort; withheld from the ranker")
    parser.add_argument("--base-url",help="pinned RCAEval directory containing cases.parquet")
    parser.add_argument("--cpg-root",type=Path)
    args=parser.parse_args()
    print(json.dumps(run(args.artifacts,args.data,args.suite,args.base_url,args.cpg_root),indent=2))
