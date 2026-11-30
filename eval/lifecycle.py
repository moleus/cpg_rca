"""Audit whether post-injection process starts identify the labelled RE3 service."""
import argparse
from bisect import bisect_left
from collections import defaultdict, Counter
import csv
import json
from pathlib import Path
import re
import sys
import pyarrow.parquet as pq

# Infrastructure lifecycle messages; no case names, ground-truth services or fault codes.
START = re.compile(r'\b(?:starting (?:the )?[^.\n]{0,40}\b(?:application|service|server|servlet engine)\b|'
                   r'starting [\w.$-]*application\b|(?:^|\s)[\w.-]*service starting\b|'
                   r'(?:server|tomcat|service) started (?:on|listening)\b|'
                   r'listening on (?:port |\[[^]]+\]:|:|\d)|started [\w.$-]*application in\b|'
                   r'application startup complete)\b',re.I)


def first_rank(scores, label):
    value=scores.get(label,0)
    return sum(v>=value for v in scores.values()) if value else None


def ranking(events, origin, offset):
    boundary=origin+offset
    changes={}
    witnesses={}
    for service,timestamps in events.items():
        a,b,c=(bisect_left(timestamps,x) for x in (boundary-300,boundary,boundary+300))
        if c-b > b-a:
            changes[service]=(c-b)-(b-a)
            witnesses[service]={"first_event_second":timestamps[b]-origin,"before":b-a,"after":c-b}
    return changes,witnesses


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    cases=[]
    for c in csv.DictReader(open(args.data/"cases.csv")):
        path=args.data/c["case"]/"logs.parquet"
        cut=int(c["inject_time"])
        table=pq.read_table(path,filters=[("timestamp",">=",cut-600),("timestamp","<",cut+480)])
        events=defaultdict(list)
        cache={}
        for ts,s,msg in zip(*(table[col].to_pylist() for col in ("timestamp","container_name","message"))):
            if not msg or not s: continue
            if msg not in cache:cache[msg]=bool(START.search(msg.split('\n',1)[0]))
            if cache[msg]: events[s].append(ts)
        for t in events.values(): t.sort()
        label=c["root_cause_service"]
        rows={}
        for offset in (-300,0,60,180):
            scores,witnesses=ranking(events,cut,offset)
            rows[offset]={"rank":first_rank(scores,label),"any_candidate":bool(scores),"candidate_count":len(scores),
                          "witness":witnesses,"scores":scores}
        cases.append({"case":c["case"],"dataset":c["dataset"],"label":label,"fault":c["fault"],
                      "observation":rows,
                      "label_events_relative_seconds":sorted({t-cut for t in events.get(label,[])})})
    summaries={}
    for ds in sorted({c['dataset'] for c in cases}):
        rows=[c for c in cases if c['dataset']==ds]
        for offset in (-300,0,60,180):
            obs=[c['observation'][offset] for c in rows]
            summaries[f"{ds}/{offset}"]={"cases":len(obs),"first":sum(r['rank']==1 for r in obs),
                                        "first_three":sum(0<(r['rank'] or 0)<=3 for r in obs),
                                        "has_votes":sum(r["any_candidate"] for r in obs)}
    args.output.write_text(json.dumps({"summary":summaries,"cases":cases},indent=2,sort_keys=True))
    print(json.dumps(summaries,sort_keys=True))


if __name__=="__main__":
    main()
