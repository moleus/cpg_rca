"""Cross-check static caller/provider pairs using linked spans from the same trace."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re

import pyarrow.parquet as pq

from eval.rca_registered_rpc import CLIENT, registrations, resolve
from research.replay_registered_rpc import download


def static_edges(artifacts,cpg_root=None):
    registry=registrations(artifacts,cpg_root)
    result=defaultdict(set)
    for path in sorted(artifacts.glob("*/*.flow.json")):
        for call in json.loads(path.read_bytes())["external_calls"]:
            name=call["callee_full_name"]
            target=resolve(name,registry)
            if target and target[0]!=path.parent.name:
                result[path.parent.name,target[0]].add(CLIENT.search(name)[2].lower())
    return result


def linked(rows):
    spans={}
    conflicts=set()
    for row in rows:
        key=(row["traceID"],row["spanID"])
        if not all(key) or not row["serviceName"]:
            continue
        value=(row["parentSpanID"],row["serviceName"],row["methodName"],row["operationName"])
        if key in spans and spans[key]!=value:
            conflicts.add(key)
        spans[key]=value
    for key in conflicts:
        del spans[key]
    for (trace,_), (parent,service,method,operation) in spans.items():
        ancestor=spans.get((trace,parent))
        if ancestor and ancestor[1]!=service:
            yield (ancestor[1],service),trace,{re.split(r"[./:]",str(x))[-1].lower()
                                              for x in (operation,method) if x}


def run(artifacts,data,suite,base,cpg_root=None):
    edges=static_edges(artifacts,cpg_root)
    counts=Counter()
    cases_with=Counter()
    matches=Counter()
    totals=Counter()
    rows=pq.read_table(download(base+"/cases.parquet",data/"cases.parquet")).to_pylist()
    cases=[r for r in rows if r["dataset"]==suite and r["has_traces"]]
    def get(case):
        rel=case["case"]+"/traces.parquet"
        return download(base+"/"+rel,data/rel)
    with ThreadPoolExecutor(4) as pool:
        for case,path in zip(cases,pool.map(get,cases)):
            split=int(case["inject_time"])*1_000_000
            fields=["traceID","spanID","parentSpanID","serviceName","methodName","operationName"]
            sample=pq.read_table(path,columns=fields,filters=[("startTime",">=",split-300_000_000),
                                                              ("startTime","<",split+300_000_000)]).to_pylist()
            seen=set()
            for pair,trace,methods in linked(sample):
                counts[pair]+=1
                seen.add(pair)
                if methods.intersection(edges.get(pair,())):
                    matches[pair]+=1
            cases_with.update(seen)
            totals["window_spans"]+=len(sample)
    return {"cases":len(cases),"window_spans":totals["window_spans"],
            "observed_missing_from_graph":[{"caller":p[0],"provider":p[1],"linked_spans":counts[p]}
                                           for p in sorted(counts) if p not in edges],
            "observed_directed_pairs":len(counts),"static_directed_pairs":len(edges),
            "static_pairs_observed":sum(bool(counts[p]) for p in edges),
            "reversed_static_pairs_observed":sum(bool(counts[b,a]) for a,b in edges),
            "static_pairs_with_operation_match":len(matches),
            "pairs":[{"caller":a,"provider":b,"methods":sorted(terms),"linked_spans":counts[a,b],
                      "matching_child_method":matches[a,b],"cases_with_link":cases_with[a,b]}
                     for (a,b),terms in sorted(edges.items())]}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("artifacts",type=Path)
    p.add_argument("data",type=Path)
    p.add_argument("suite")
    p.add_argument("base_url")
    p.add_argument("--cpg-root",type=Path)
    a=p.parse_args()
    print(json.dumps(run(a.artifacts,a.data,a.suite,a.base_url,a.cpg_root),indent=2))
