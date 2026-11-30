"""Frozen out-of-suite evaluation of template composition and process lifecycle signals."""
import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import pyarrow.parquet as pq

from eval.lifecycle import START
from eval.log_mix import site, signals, rank, fuse
from eval.rca_rank import profiles, log_scores
from eval.trace_evidence import BASE, fetch


def methods(prev, post, oldmix, newmix, boot_pre, boot_post):
    logs = log_scores(profiles([(s,m,n) for (s,m),n in prev.items()],
                               [(s,m,n) for (s,m),n in post.items()]))
    original = fuse([logs[k] for k in ("error_change","stack_change","volume_change")])
    mix = signals(oldmix,newmix)["mix_peak"]
    boot = {s:n-boot_pre[s] for s,n in boot_post.items() if n>boot_pre[s]}
    # Rule fixed on RE3 only. Require a clear, large within-service composition change.
    leaders=sorted(mix.values(),reverse=True)+[0,0]
    use_mix=(leaders[0]>=.15 and leaders[0]-leaders[1]>=.05)
    return {"volume":logs["volume_change"],"rrf":original,"mix":mix,
            "gap_gate":mix if use_mix else original,"boot":boot,
            "boot_then_rrf":boot if boot else original}, use_mix


def analyze(path, case):
    cut=int(case["inject_time"])
    table=pq.read_table(path,columns=["timestamp","container_name","message"],
                        filters=[("timestamp",">=",cut-600),("timestamp","<",cut+360)])
    # Keep only integer counts; cache normalized classes per case.
    halves={off:[(Counter(),defaultdict(Counter),Counter()) for _ in range(2)]
            for off in (-300,0,60)}
    cache={}
    for ts,s,msg in zip(*(table[col].to_pylist() for col in table.column_names)):
        if not s:continue
        msg=msg or ""
        if msg not in cache:
            cache[msg]=site(msg), bool(msg and START.search(msg.split('\n',1)[0]))
        tmpl,boot=cache[msg]
        for offset, sides in halves.items():
            dt=ts-cut-offset
            if -300<=dt<300:
                counts,mix,starts=sides[dt>=0]
                counts[s,msg]+=1
                if msg:mix[s][tmpl]+=1
                if boot:starts[s]+=1
    result={}
    for offset, (left,right) in halves.items():
        scores,gate=methods(left[0],right[0],left[1],right[1],left[2],right[2])
        result[offset]={"mix_selected":gate,"observations":[left[0].total(),right[0].total()],
                        "scores":scores}
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset",required=True)
    parser.add_argument("--revision",required=True)
    parser.add_argument("--cache",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if args.dataset not in {f"RE{n}-{s}" for n in (2,3) for s in ("OB","SS","TT")}:
        parser.error("Choose RE2 or RE3 and OB,SS,TT")
    if len(args.revision)!=40 or any(c not in "0123456789abcdef" for c in args.revision):
        parser.error("Use a full HF dataset SHA")
    base=f"{BASE}/resolve/{args.revision}"
    root=args.cache/args.revision
    index=pq.read_table(fetch(f"{base}/cases.parquet",root/"cases.parquet")).to_pylist()
    cases=[c for c in index if c["dataset"]==args.dataset]
    observed=[c for c in cases if c["has_logs"]]
    if len(cases)!=(90 if args.dataset.startswith("RE2") else 30):
        raise ValueError(f"Unexpected case count {len(cases)}")
    def download(c):
        rel=c["case"]+"/logs.parquet"
        return fetch(f"{base}/{rel}",root/rel)
    reports=[]
    with ThreadPoolExecutor(4) as pool:
        for c, path in zip(observed,pool.map(download,observed)):
            windows=analyze(path,c)
            # Ground truth enters only evaluation. Prior uses other fault codes.
            prior=Counter(other["root_cause_service"] for other in cases if c["fault"]!=other["fault"])
            for offset,window in windows.items():
                window["scores"]["prior_other_faults"]=dict(prior)
                window["ranks"]={m:rank(s,c["root_cause_service"]) for m,s in window["scores"].items()}
            reports.append({"case":c["case"],"label":c["root_cause_service"],"fault":c["fault"],
                            "sha256":sha256(path.read_bytes()).hexdigest(),"windows":windows})
    summary={}
    for off in (-300,0,60):
        subset=[c["windows"][off] for c in reports]
        summary[off]={m:{"first":sum(r["ranks"][m]==1 for r in subset),
                         "top3":sum(0<(r["ranks"][m] or 0)<=3 for r in subset),
                         "found":sum(r["ranks"][m] is not None for r in subset)}
                      for m in subset[0]["ranks"]}
        summary[off]["n_cases"]=len(cases)
        summary[off]["available"]=len(subset)
        summary[off]["chose_mix"]=sum(r["mix_selected"] for r in subset)
    args.output.write_text(json.dumps({"dataset":args.dataset,"revision":args.revision,"summary":summary,
                                     "missing":[c["case"] for c in cases if not c["has_logs"]],
                                     "cases":reports},sort_keys=True,indent=2))
    print(json.dumps(summary,sort_keys=True))


if __name__=="__main__":
    main()
