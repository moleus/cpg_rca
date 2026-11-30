"""Replay a fixed, label-free object extension for the published Cloud-OpsBench panel."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import json
from pathlib import Path
import re

from resource_transfer import BASE, REF, GROUPS, fetch, predict, signals, rank


NS = "boutique"
def key(resource):
    return "GetResources:"+json.dumps({"resource_type":resource,"name":"","namespace":NS},
                                       separators=(",",":"))


KEYS={r:key(r) for r in ["nodes","resourcequota","events"]}
UNIT={"":1,"m":Decimal(".001"),"Ki":1024,"Mi":1024**2,"Gi":1024**3,
      "Ti":1024**4,"k":1000,"M":10**6,"G":10**9}
QUANTITY=r"(\d+(?:\.\d+)?)(Ki|Mi|Gi|Ti|m|k|M|G)?"


def extended(data):
    # Receives three preselected broad response bodies only; caller never passes metadata.
    evidence={}
    for line in data.get("nodes","").splitlines():
        bits=line.split()
        if len(bits)>=2 and set(bits[1].split(","))&{"NotReady","Unknown"}:
            evidence.setdefault("node/"+bits[0],set()).add("node_status")
    for line in data.get("resourcequota","").splitlines():
        for m in re.finditer(r":\s*"+QUANTITY+r"\s*/\s*"+QUANTITY+r"(?=$|[\s,])",line):
            used,u1,hard,u2=m.groups()
            numerator=Decimal(used)*UNIT[u1 or ""]
            denominator=Decimal(hard)*UNIT[u2 or ""]
            if denominator>0 and numerator>=denominator:
                evidence.setdefault("namespace/"+NS,set()).add("saturated_quota")
    for line in data.get("events","").splitlines():
        if not re.search(r"\bWarning\b",line):
            continue
        node=re.search(r"\bnode/([\w.-]+)",line,re.I)
        if node and re.search(r"NotReady|NodeStatusUnknown|DiskPressure|MemoryPressure|PIDPressure",line,re.I):
            evidence.setdefault("node/"+node[1],set()).add("warning_event")
        if re.search(r"exceeded quota|quota.{0,30}exceeded|quota.{0,30}forbidden",line,re.I):
            evidence.setdefault("namespace/"+NS,set()).add("quota_denied_event")
    return evidence


def measure(scope):
    cache=fetch(f"{BASE}/benchmark/boutique/{scope}/tool_cache.json")
    broad={r:cache[k] for r,k in KEYS.items() if isinstance(cache.get(k),str)}
    evidence=extended(broad)
    # Frozen exclusion set in the previous 98-case calibration was empty.
    baseline=predict(signals(cache),set())["readiness_first"]
    original={"app/"+p:s for p,s in baseline.items() if s>0}
    # All object alarms get equal priority. Preserve the entire app list and
    # its order, including ties. Avoid defining priorities from class prevalence.
    combined=original.copy()
    combined.update(dict.fromkeys(evidence,max(original.values(),default=0)+1))
    meta=fetch(f"{BASE}/benchmark/boutique/{scope}/metadata.json")["result"]
    label=meta["fault_object"]
    coverage={r:("absent" if k not in cache else "wrong_format" if r not in broad
                else "empty" if not broad[r].strip() else "nonempty") for r,k in KEYS.items()}
    return dict(scope=scope,label=label,coverage=coverage,before=rank(original,label),
                after=rank(combined,label),objects={p:sorted(v) for p,v in evidence.items()},
                get_events_named_keys=sum(k.startswith("GetEvents:") for k in cache))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group",choices=GROUPS)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    tree=fetch(f"https://api.github.com/repos/LLM4Ops/Cloud-OpsBench/git/trees/{REF}?recursive=1")
    if tree.get("truncated"):
        raise ValueError("Incomplete tree")
    pattern=re.compile(r"benchmark/boutique/("+args.group+r"/[0-9]+)/metadata\.json$")
    scopes=sorted(m.group(1) for f in tree["tree"] if (m:=pattern.fullmatch(f["path"])))
    if not scopes:
        raise ValueError("No scopes")
    with ThreadPoolExecutor(max_workers=8) as pool:
        rows=list(pool.map(measure,scopes))
    args.output.write_text(json.dumps(dict(commit=REF,keys=KEYS,rows=rows),indent=2))
    # Compact row encoding in stdout enables independent analysis without API ZIP access.
    for r in rows:
        print("OBJECT_RESULT",json.dumps(r,separators=(",",":")))


if __name__=="__main__":
    main()
