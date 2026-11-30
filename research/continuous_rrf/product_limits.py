"""Apply the continuous-k certificate to the three actual CLI log channels and scoped RPC."""
import argparse
from fractions import Fraction
import json
from pathlib import Path

from certificate import direct, sweep
from product_snapshot import load

SIGNALS=("error_change","stack_change","volume_change")


def convert(row,rpc):
    channels=[row["logs"][k] for k in SIGNALS]
    if rpc:
        channels.append(row["scoped_rpc"])
    candidates=set().union(*(s.keys() for s in channels))
    observations={}
    for s in sorted(candidates):
        vector=[]
        for channel in channels:
            score=channel.get(s,0)
            rank=1+sum(v>score for v in channel.values()) if score>0 else 0
            vector.append([score,rank])
        observations[s]=vector
    return dict(case=row["case"],dataset=row["dataset"],label=row["label"],
                offset=row["offset_seconds"],services=observations)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ranking_dir",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    if args.ranking_dir.is_dir():
        paths=["experiments/rca-rank/re3-profiles.jsonl","results/re3-profiles--60.jsonl",
               "results/re3-profiles-60.jsonl"]
        raw=[json.loads(line) for p in paths for line in (args.ranking_dir/p).read_text().splitlines()]
        assert len(raw)==len({(r["case"],r["offset_seconds"]) for r in raw})==270
    else:
        packed=load(args.ranking_dir)
    results={}
    for mode in ("cli_logs","cli_logs_scoped_rpc"):
        rpc=mode.endswith("rpc")
        if args.ranking_dir.is_dir():
            subset=[convert(r,rpc) for r in raw if not rpc or r["dataset"]=="RE3-OB"]
        else:
            width=4 if rpc else 3
            subset=[]
            for name,dataset,offset,gold,rivals in packed:
                if rpc and dataset!="RE3-OB":
                    continue
                vectors={"label":gold, **{str(i):row for i,row in enumerate(rivals)}}
                services={s:[[0,r] for r in v[:width]] for s,v in vectors.items()}
                subset.append(dict(case=name,dataset=dataset,offset=offset,label="label",services=services))
        for offset in (-60,0,60,"pooled"):
            selected=[r for r in subset if offset=="pooled" or r["offset"]==offset]
            result=sweep(selected)
            result["k025"]=direct(selected,Fraction(1,4))
            results[f"{mode}/{offset}"]=result
            print(mode,offset,len(selected),result["k60"],result["k025"],
                  {m:data["maximum"] for m,data in result["maxima"].items()},flush=True)
    args.output.write_text(json.dumps(results,indent=2))


if __name__=="__main__":
    main()
