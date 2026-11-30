"""Frozen comparison on held-out Online Boutique infrastructure fault recordings."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from itertools import chain
import argparse
import json
from pathlib import Path
import re
import time
from urllib.request import Request, urlopen

from cloudops_replay import REF, rrf, LOCAL_ERROR

BASE = "https://raw.githubusercontent.com/LLM4Ops/Cloud-OpsBench/" + REF
GROUPS = ("admission","infrastructure","performance","runtime","scheduling","service","startup")


def fetch(url):
    for attempt in range(4):
        try:
            with urlopen(Request(url,headers={"User-Agent":"rca-research-replay"}),timeout=90) as reply:
                return json.load(reply)
        except OSError:
            if attempt==3:
                raise
            time.sleep(2**attempt)


def workload(pod):
    return re.sub(r'-[a-z0-9]{8,10}-[a-z0-9]{5}$|-[0-9]+$', '', pod)


def signals(cache):
    error_rate,counts,exc,restarts,unready,empty,observed={},{},{},{},{},{},set()
    for key,body in cache.items():
        name,_,args=key.partition(":")
        if name not in ("GetResources","GetErrorLogs"):
            continue
        args=json.loads(args)
        if name=="GetErrorLogs":
            s=args["service_name"]
            if not isinstance(body,dict):
                continue
            counts[s]=int(body.get("total_errors",0))
            error_rate[s]=float(body.get("total_error_ratio",0))
            exc[s]=sum(int(p["count"]) for p in body.get("patterns",[]) if
                       "rpc error: code" not in p["sample"].lower() and LOCAL_ERROR.search(p["sample"]))
            continue
        if args.get("namespace")!="boutique" or args.get("name") or not isinstance(body,str):
            continue
        for line in body.splitlines()[1:]:
            f=line.split()
            if args["resource_type"]=="endpoints" and len(f)>=2:
                observed.add(f[0])
                if f[1].lower()=="<none>":
                    empty[f[0]]=1
            if args["resource_type"]=="pods" and len(f)>=4 and '/' in f[1]:
                a,b=f[1].split('/',1)
                if a.isdigit() and b.isdigit():
                    s=workload(f[0])
                    unready[s]=max(unready.get(s,0),int(a)<int(b) or f[2]!="Running")
                    if f[3].isdigit():
                        restarts[s]=max(restarts.get(s,0),int(f[3]))
    return dict(counts=counts,rates=error_rate,local=exc,restarts=restarts,unready=unready,
                empty=empty,observed=sorted(observed))


def prepare(scope):
    path=f"{BASE}/benchmark/boutique/{scope}/"
    telemetry=signals(fetch(path+"tool_cache.json"))
    meta=fetch(path+"metadata.json")["result"]
    return dict(scope=scope,label=meta["fault_object"],mechanism=meta["root_cause"],data=telemetry)


def leading(scores):
    return {k:v for k,v in scores.items() if v>0}


def rank(scores,label):
    return sum(x>=scores[label] for x in scores.values()) if scores.get(label,0)>0 else None


def predict(data,ignore):
    logs=rrf(data["counts"],data["rates"],data["local"])
    empty=leading({k:v for k,v in data["empty"].items() if k not in ignore})
    unavailable=leading(data["unready"])
    high=rrf(unavailable,empty)
    return dict(errors=data["rates"],rrf_logs=logs,unready=unavailable,empty=empty,
                all_rrf=rrf(data["counts"],data["rates"],data["local"],data["restarts"],unavailable,empty),
                readiness_first=high or data["rates"],restarts=data["restarts"])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    tree=fetch(f"https://api.github.com/repos/LLM4Ops/Cloud-OpsBench/git/trees/{REF}?recursive=1")
    if tree.get("truncated"):
        raise ValueError("Incomplete index")
    pattern=re.compile(r"benchmark/boutique/([^/]+/[0-9]+)/metadata\.json$")
    scopes=sorted(m.group(1) for f in tree["tree"] if (m:=pattern.fullmatch(f["path"])))
    if len(scopes)!=550 or {s.split('/')[0] for s in scopes}!={"codedefect",*GROUPS}:
        raise ValueError("Changed benchmark population")
    with ThreadPoolExecutor(max_workers=8) as pool:
        cases=list(pool.map(prepare,scopes))
    train=[r for r in cases if r["scope"].startswith("codedefect/")]
    test=[r for r in cases if r not in train]
    if (len(train),len(test))!=(98,452):
        raise ValueError("Unexpected sizes")
    support=Counter(chain.from_iterable(r["data"]["observed"] for r in train))
    blank=Counter(chain.from_iterable(r["data"]["empty"] for r in train))
    ignore={s for s,n in blank.items() if n>=.95*support[s] and support[s]>=.90*len(train)}
    rows=[]
    for r in test:
        predictions=predict(r["data"],ignore)
        # Exact workload identities only. Unmappable ground truth remains a miss in all-452.
        target=r["label"].removeprefix("app/") if r["label"].startswith("app/") else None
        rows.append(dict(scope=r["scope"],label=r["label"],mechanism=r["mechanism"],eligible=bool(target),
                         ranks={k:rank(v,target) for k,v in predictions.items()}))
    def totals(rows):
        return dict(n=len(rows),eligible=sum(r["eligible"] for r in rows),
                    rankings={k:dict(first=sum(r["ranks"][k]==1 for r in rows),
                                     top3=sum((r["ranks"][k] or 1e9)<=3 for r in rows),
                                     found=sum(r["ranks"][k] is not None for r in rows))
                              for k in rows[0]["ranks"]})
    groups={g:totals([r for r in rows if r["scope"].startswith(g+"/")]) for g in GROUPS}
    summary=dict(commit=REF,train=98,ignored_endpoints=sorted(ignore),test=totals(rows),
                 by_family=groups,object_types=dict(Counter(r["label"].split('/')[0] for r in rows)))
    print("RCA_RESOURCE_TRANSFER",json.dumps(summary),flush=True)
    args.output.write_text(json.dumps(dict(summary=summary,rows=rows),indent=2))


if __name__=="__main__":
    main()
