"""Call the pinned product runtime on the same saved incident events with and without FLOW."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import logging
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

import pandas as pd
import pyarrow.parquet as pq

import runtime_analyzer
from src.online import service_ranking
from eval.rca_rank import SIGNALS, fuse as historical_fuse, log_scores, profiles
from eval.rca_rank_benchmark import load_windows
from eval.rca_flow_projection import graph_scores, project
from eval.rca_registered_rpc import registrations

DATASET = "https://huggingface.co/datasets/phamquiluan/RCAEval/resolve/8b6c06a7a15bcecdbf70b611a13b789c5925dc17"


def download(name, root):
    dest = root/name
    if not dest.is_file():
        dest.parent.mkdir(parents=True,exist_ok=True)
        subprocess.run(["curl","-fsSL","--retry","5","--retry-all-errors","--max-time","240",
                        DATASET+"/"+name,"-o",str(dest)+".part"],check=True)
        Path(str(dest)+".part").replace(dest)
    return dest


def grouping(scores):
    ordered=sorted(scores, key=lambda x:(-scores[x],x))
    groups=[]
    for service in ordered:
        if not groups or scores[groups[-1][0]] != scores[service]:
            groups.append([])
        groups[-1].append(service)
    return groups


def bound(scores,label):
    if label not in scores:
        return None
    return [1+sum(v>scores[label] for v in scores.values()),sum(v>=scores[label] for v in scores.values())]


def rounding_observer(original, audit, label):
    def record(channels):
        channels=list(channels)
        result=original(channels)
        sequential={}
        for channel in channels:
            for service,value in channel.items():
                if value>0:
                    rank=1+sum(v>value for v in channel.values())
                    sequential[service]=sequential.get(service,0.)+1/(60+rank)
        assert set(result)==set(sequential)
        audit.update(changed_float_scores=sum(result[k]!=v for k,v in sequential.items()),
                     service_scores=len(result), changed_groups=grouping(result)!=grouping(sequential),
                     changed_label_bounds=bound(result,label)!=bound(sequential,label))
        return result
    return record


def metric_table(examples, key, mode):
    ranks=[c[key][mode] for c in examples]
    denominator=len(ranks)
    numbers={}
    for k in (1,3,5):
        count=sum(bool(r and r[1]<=k) for r in ranks)
        numbers[str(k)]={"hits":count,"rate":count/denominator}
    numbers["mrr"]=sum(1/r[1] for r in ranks if r)/denominator
    return numbers


def run(args):
    logging.disable(logging.INFO)
    root=args.data
    rows=pq.read_table(download("cases.parquet",root)).to_pylist()
    cases=sorted((r for r in rows if r["dataset"]==args.suite),key=lambda r:r["case"])
    assert all(c["has_logs"] for c in cases)
    k=300
    old_catalog=project(args.graph,registry=registrations(args.graph,args.cpg))
    details=[]
    with ThreadPoolExecutor(4) as pool, tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        empty=tmp/"no-artifacts"
        empty.mkdir()
        for case_no,(r,path) in enumerate(zip(cases,pool.map(lambda c:download(c["case"]+"/logs.parquet",root),cases))):
            label=r["root_cause_service"]
            center=int(r["inject_time"])
            # Include boundary rows outside each half-open scoring window for the native CSV reader.
            table=pq.read_table(path,columns=["timestamp","container_name","message"],
                filters=[("timestamp",">=",center-k-1),("timestamp","<=",center+k)])
            csv_path=tmp/"events.csv"
            table.to_pandas().to_csv(csv_path,index=False)
            before,after=load_windows(path,center)
            features=log_scores(profiles(before,after))
            channels=[features[s] for s in SIGNALS]
            old_rpc=graph_scores(old_catalog,before,after)[1]
            record={"case":r["case"],"label":label,"input_sha256":sha256(path.read_bytes()).hexdigest(),
                    "product":{},"historical":{},"rounding":{},"comparison":{},"native_cli":[]}
            for mode in ("logs","graph"):
                out=tmp/"report.json"
                cli=["--logs",str(csv_path),"--inject-time",str(center),"--rank-window-sec",str(k),
                     "--rank-limit","999","--artifacts-dir",str(args.graph if mode=="graph" else empty),"--output",str(out)]
                if mode=="graph":
                    cli.extend(["--cpg-root",str(args.cpg)])
                audit={}
                # Observe channel values, return the actual product result without modification.
                with patch.object(service_ranking,"fuse",rounding_observer(service_ranking.fuse,audit,label)):
                    assert runtime_analyzer.main(cli)==0
                packet=json.loads(out.read_bytes())
                assert packet["windows"]["before_events"]==sum(n for _,_,n in before)
                assert packet["windows"]["after_events"]==sum(n for _,_,n in after)
                assert not packet["tied_at_budget"]
                if case_no in {0,len(cases)//2,len(cases)-1}:
                    subprocess.run([sys.executable,runtime_analyzer.__file__,*cli],check=True,
                                   stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                    assert packet==json.loads(out.read_bytes())
                    record["native_cli"].append(mode)
                new={c["service"]:c["score"] for c in packet["candidates"]}
                old=historical_fuse([*channels,old_rpc] if mode=="graph" else channels)
                record["product"][mode]=bound(new,label)
                record["historical"][mode]=bound(old,label)
                record["rounding"][mode]=audit
                record["comparison"][mode]={"changed_candidates":set(new)!=set(old),"changed_groups":grouping(new)!=grouping(old),
                    "changed_float_scores":sum(new.get(s)!=old.get(s) for s in new.keys()|old.keys())}
            details.append(record)
    result={"suite":args.suite,"n":len(details),"source_revision":DATASET.rsplit("/",1)[1],"cases":details,"metrics":{}}
    for key in ("product","historical"):
        result["metrics"][key]={mode:metric_table(details,key,mode) for mode in ("logs","graph")}
    result["rounding"]={mode:dict(sum((Counter(c["rounding"][mode]) for c in details),Counter())) for mode in ("logs","graph")}
    result["native_cli_invocations"]=sum(len(c["native_cli"]) for c in details)
    result["historical_comparison"]={mode:{
        "candidate_set_changed":sum(c["comparison"][mode]["changed_candidates"] for c in details),
        "rank_groups_changed":sum(c["comparison"][mode]["changed_groups"] for c in details),
        "label_bounds_changed":sum(c["product"][mode]!=c["historical"][mode] for c in details),
        "float_scores_changed":sum(c["comparison"][mode]["changed_float_scores"] for c in details)
        } for mode in ("logs","graph")}
    print(json.dumps({key:v for key,v in result.items() if key!="cases"},sort_keys=True))
    args.out.write_text(json.dumps(result,indent=2)+"\n")
    # Compact per-case results survive Actions artifact expiration.
    print("PAIR_ROWS "+json.dumps([[r["case"],r["product"]["logs"],r["product"]["graph"]] for r in details],
                                  separators=(",",":")))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("graph","cpg","data","out"):
        p.add_argument("--"+name,required=True,type=Path)
    p.add_argument("--suite",required=True)
    run(p.parse_args())
