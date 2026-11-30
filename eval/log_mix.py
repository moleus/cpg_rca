"""Measure changes in the messages emitted by a service, conditional on its volume."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import sys

import pyarrow.parquet as pq

JAVA = re.compile(r'\b(?:TRACE|DEBUG|INFO|WARN|ERROR|FATAL)\b.*?---\s*\[[^]]+\]\s+([\w.$]+)\s*:\s*(.*)')
VERB = re.compile(r'^(GET|HEAD|PUT|POST|DELETE|PATCH)\s+(\S+)\s+(\d{3}|-)')
CALLER = re.compile(r'\bcaller=([^ ]+).*?\bmethod=([^ ]+)')
IDENT = re.compile(r'\b(?:[\da-fA-F]{8,}|[\w.+-]+@[\w.-]+|(?=\w*\d)[\w-]+|\w{26,})\b')
PUNCT = re.compile('[^A-Za-z#]+')
PREFIX = re.compile(r'^\[[^]]+\]\s*')


def site(message):
    """Coarse log class with bounded tokens; never serialize raw text."""
    first = message.split('\n',1)[0].strip()
    if first[:1] == "{":
        try:
            event = json.loads(first)
            if isinstance(event,dict) and "msg" in event and "id" in event:
                return f"jsonid:{event['id']}"
        except (ValueError,TypeError):
            pass
    match = JAVA.search(first)
    logger = ""
    if match:
        logger, first = match.groups()
        first = PREFIX.sub("",first)
    match = VERB.match(first)
    if match:
        verb,path,status = match.groups()
        route = IDENT.sub("#",path.split("?",1)[0])
        return f"http:{verb}/{route}/{status}"
    match = CALLER.search(first)
    if match:
        return "/".join(match.groups())
    words = PUNCT.sub(" ",IDENT.sub("#",first)).lower().split()[:5]
    return logger+" | "+" ".join(words)


def signals(before, after):
    out = {k:{} for k in ("mix_js","mix_peak","mix_missing","mix_new")}
    for svc in before.keys() & after.keys():
        pre,post = before[svc],after[svc]
        m,n = pre.total(),post.total()
        if min(m,n)<10:
            continue
        terms = []
        peak = absent = novel = 0
        for key in pre.keys() | post.keys():
            a,b = pre[key],post[key]
            p,q = a/m,b/n
            mid=(p+q)/2
            j = (p*math.log2(p/mid) if p else 0)+(q*math.log2(q/mid) if q else 0)
            terms.append(.5*j)
            # Ignore a template seen only a handful of times in the combined window.
            if a+b >= 5:
                peak=max(peak,abs(p-q))
                if b==0: absent=max(absent,p)
                if a==0: novel=max(novel,q)
        for k,v in (("mix_js",math.fsum(terms)),("mix_peak",peak),("mix_missing",absent),
                    ("mix_new",novel)):
            if v>0: out[k][svc]=v
    return out


def fuse(channels):
    scores = Counter()
    for ch in channels:
        ordered = sorted((v for v in ch.values() if v>0), reverse=True)
        for s,v in ch.items():
            if v>0: scores[s]+=1/(61+ordered.index(v))
    return dict(scores)


def rank(scores,label):
    v=scores.get(label,0)
    return sum(value>=v for value in scores.values()) if v>0 else None


def analyze(path,c,profiles):
    start=int(c["inject_time"])
    window=300
    table=pq.read_table(path,columns=["timestamp","container_name","message"],
                        filters=[("timestamp",">=",start-window-60),("timestamp","<",start+window+60)])
    buckets={delay:[defaultdict(Counter),defaultdict(Counter)] for delay in profiles}
    site_cache={}
    for ts,svc,msg in zip(*(table[col].to_pylist() for col in table.column_names)):
        if not svc or not msg: continue
        key=site_cache.get(msg)
        if key is None:
            key=site_cache[msg]=site(msg)
        for delay,counts in buckets.items():
            elapsed=ts-start-delay
            if -window<=elapsed<window:
                counts[elapsed>=0][svc][key]+=1
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    outputs=[]
    for delay,counts in buckets.items():
        p=profiles[delay][c["case"]]
        if p["input_sha256"]!=digest: raise ValueError(f"mismatched source for {c['case']}")
        scores=signals(*counts)
        logs=[p["logs"][k] for k in ("error_change","stack_change","volume_change")]
        if c["dataset"]=="RE3-OB":
            logs.append(p["scoped_rpc"])
        curr=fuse(logs)
        results={**scores,"original":curr}
        for k,s in scores.items():
            results["original_plus_"+k]=fuse([*logs,s])
        label=c["root_cause_service"]
        # Simple necessary condition to be a unique winner in monotone fusion.
        def blockers(channels):
            return sorted(s for s in set().union(*channels) if s!=label and
                          all(ch.get(s,0)>=ch.get(label,0) for ch in channels))
        outputs.append({"case":c["case"],"dataset":c["dataset"],"label":label,"fault":c["fault"],
                        "offset":delay,"sha256":digest,"positive_rows":[sum(x.total() for x in side.values()) for side in counts],
                        "ranks":{k:rank(s,label) for k,s in results.items()},
                        "scores":scores,"original_blockers":blockers(logs),
                        "new_blockers":blockers([*logs,*scores.values()])})
    return outputs


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data",type=Path,required=True)
    parser.add_argument("--ranking",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    a=parser.parse_args()
    files={0:"experiments/rca-rank/re3-profiles.jsonl",-60:"results/re3-profiles--60.jsonl",
           60:"results/re3-profiles-60.jsonl"}
    profiles={delay:{c["case"]:c for c in map(json.loads,(a.ranking/f).read_text().splitlines())}
              for delay,f in files.items()}
    rows=[]
    with (a.data/"cases.csv").open(newline="") as src:
        for c in csv.DictReader(src):
            rows.extend(analyze(a.data/c["case"]/"logs.parquet",c,profiles))
    assert len({c["case"] for c in rows})==90
    summary={}
    for dataset in sorted({c["dataset"] for c in rows}):
        for delay in profiles:
            cases=[c for c in rows if c["dataset"]==dataset and c["offset"]==delay]
            scores={}
            for name in cases[0]["ranks"]:
                ranked=[c["ranks"][name] for c in cases]
                scores[name]={"first":ranked.count(1),"top3":sum(0<(r or 0)<=3 for r in ranked),
                              "available":sum(r is not None for r in ranked)}
            summary[f"{dataset}/{delay}"]={"scores":scores,"cases":len(cases),
                                           "original_ceiling":sum(not c["original_blockers"] for c in cases),
                                           "augmented_ceiling":sum(not c["new_blockers"] for c in cases)}
    a.output.write_text(json.dumps({"summary":summary,"cases":rows},sort_keys=True,indent=2))
    print(json.dumps(summary,sort_keys=True))


if __name__=="__main__":
    main()
