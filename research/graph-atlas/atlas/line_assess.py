"""Reproduce the sealed score hashes and join frozen targets at evaluation only."""
import csv
import hashlib
import lzma
import os
import sys
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

import numpy as np

from whole import choice, line_rules as rules
from whole.body_signal import row_hash
from whole.fourteenth_tables import sign
from .line_tables import OUT, check_seal, save

ROOT = OUT.parent
MODELS = ("initialized","registered")
EXTRA = dict(shared="numeric",shared_swap="swapped",shared_union="combined",
             retry_loop="loop",retry_combined="combined")
ALL = rules.ARMS + rules.MOVED + tuple(EXTRA)
DEV = "seventeenth"
WAVES = [*choice.WAVES,"fifteenth","sixteenth",DEV]


def index(path):
    rows = choice.read(path)
    d = {r["issue"]:r for r in rows}
    assert len(d)==len(rows)
    return d


def candidates(w,selected):
    with lzma.open(ROOT/w/"methods.tsv.xz","rt") as f:
        reader = csv.reader(f,delimiter="\t")
        assert next(reader)==choice.HEADER
        for key,part in groupby(reader,lambda r:r[0]):
            if key in selected:
                yield key,list(part)


def score_index():
    data = {(r["issue"],r["model"],r["arm"]):r for r in choice.read(OUT/"receipts.csv")}
    assert len(data)==3460
    retry,shared = [ {(r["issue"],r["model"],r["arm"]):r for r in choice.read(OUT/(name+".csv"))}
                      for name in ("retry","shared") ]
    for k,m,arm in list(data):
        if arm!="base":
            continue
        for extra,original in EXTRA.items():
            existing = data[k,m,original]
            source = shared if extra.startswith("shared") else retry
            alt = source.get((k,m,original))
            if alt and (source is shared or existing["status"]=="failed"):
                assert not alt.get("error")
                data[k,m,extra] = dict(alt,status="ok")
            else:
                data[k,m,extra] = dict(existing,copy=original)
    return data


def verify(w,k,rows,audit,marks,moved,receipts):
    assert row_hash(rows)==audit["order"] and len(rows)==int(audit["pool"])
    tiers = rules.tiers(rows,marks,moved)
    with np.load(Path(os.environ["OUTPUT"])/w/(k+".npz")) as f:
        bases = {name:f[name] for name in MODELS}
    assert np.array_equal(bases["initialized"],[float(r[4] or 0) for r in rows])
    vectors = {}
    for model in MODELS:
        for arm,tier in tiers.items():
            r = receipts.pop((k,model,arm))
            assert r["wave"]==w
            if r["status"]=="failed":
                assert audit["error"] and arm in ("combined","loop","numeric","swapped")
                vectors[model,arm] = None
                continue
            assert r["status"]=="ok" and int(r["promoted"])==tier.sum()
            vector = rules.promote(bases[model],tier)
            assert hashlib.sha256(vector.astype("<f8").tobytes()).hexdigest()==r["scores"]
            cutoff = np.partition(vector,-10)[-10]
            assert int(r["ahead"])==(vector>cutoff).sum() and int(r["tied"])==(vector==cutoff).sum()
            vectors[model,arm] = vector
        for arm in EXTRA:
            rec = receipts.pop((k,model,arm))
            if "copy" in rec:
                vectors[model,arm] = vectors[model,rec["copy"]]
                continue
            ids = set(rec["ids"].split())
            mask = np.array([r[1] in ids for r in rows])
            assert len(ids)==mask.sum()==int(rec["promoted"])
            vector = rules.promote(bases[model],mask)
            assert hashlib.sha256(vector.astype("<f8").tobytes()).hexdigest()==rec["scores"]
            vectors[model,arm] = vector
    return vectors


def assess():
    audit = index(OUT/"audit.csv")
    archival = {(r["wave"],r["issue"]):r["any"] for r in choice.read(Path("results/archive-cases.csv"))}
    roles = {(r["issue"],r["id"]):r["role"] for r in choice.read(Path("results/seventeenth-roles.csv"))}
    original = {(r["issue"],r["id"]):r for r in choice.read(ROOT/DEV/"sensitivity/edits.csv")}
    peer = {(r["issue"],r["id"]):r for r in choice.read(Path("results/seventeenth-lines.csv"))}
    marks = defaultdict(list)
    for r in choice.read(OUT/"marks.csv"):
        marks[r["issue"]].append(dict(r,id=int(r["id"]),production=int(r["production"])))
    receipts = score_index()
    shifts = index(ROOT/"ninth/observations-build.csv")
    moved = {(r["issue"],r["id"]):int(r["moved_exact"])
             for r in choice.tsv(ROOT/"ninth/observations.tsv.gz")}
    cases,edits = [],[]
    for w in WAVES:
        data = index(ROOT/w/"all-audit.csv")
        keys = {k for k,r in audit.items() if r["wave"]==w}
        targets = defaultdict(set)
        for r in choice.tsv(ROOT/w/"targets.tsv.gz"):
            if r["issue"] in keys:
                targets[r["issue"]].add(r["method"])
        for k,rows in candidates(w,keys):
            a = data[k]
            assert a["primary"]=="1" and int(a["pool"])==len(rows)
            vec = np.array([moved.get((k,r[1]),-1) for r in rows]) if w=="ninth" else None
            scores = verify(w,k,rows,audit.pop(k),marks.pop(k,[]),vec,receipts)
            info = dict(wave=w,issue=k,repo=a["repo"],overlap=archival[w,k] if w!=DEV else "",
                        shifts=shifts[k]["shifts"] if w=="ninth" else "",pool=len(rows))
            gold = targets.pop(k)
            selected = np.flatnonzero(choice.labels_for([r[2] for r in rows],gold))
            assert len(gold)==int(a["gold"]) and len(selected)==int(a["mapped"])
            assert len(gold)==len(selected), "unmapped key requires a separate status"
            for model in MODELS:
                records = []
                for i in selected:
                    idx = rows[i][1]
                    entry = dict(**info,model=model,id=idx,role=roles.get((k,idx),""))
                    for arm in ALL:
                        v = scores.get((model,arm))
                        entry[arm] = "" if v is None else int((v>=v[i]).sum())
                    if w==DEV:
                        old = original[k,idx]
                        assert old["role"]==entry["role"] and entry["base"]==int(old[model])
                        if model=="initialized":
                            p = peer.pop((k,idx))
                            assert p["method"]==rows[i][2]
                            assert [entry[t] for t in ALL[:3]]==[int(p[t]) for t in ("prior","line_two","line_only")]
                    records.append(entry)
                edits.extend(records)
                for view in (["all","behavior"] if w==DEV else ["all"]):
                    subset = [r for r in records if view=="all" or r["role"]==view]
                    record = dict(**info,model=model,view=view,keys=len(subset))
                    for arm in ALL:
                        v = scores.get((model,arm))
                        record[arm] = "" if v is None else min((r[arm] for r in subset),default=0)
                    if model=="initialized" and view=="all":
                        assert record["base"]==int(a["initialized"])
                    cases.append(record)
        assert not targets
        print("checked",w,len(keys),flush=True)
    assert not audit and not receipts and not peer and not marks
    assert len(cases)==496 and len(edits)==2*(1027+24)
    save("cases",cases)
    save("edits",edits)


def groups(r):
    if r["wave"]==DEV:
        return ["development"] if r.get("view","all")=="all" else ["behavior"]
    result = ["transfer",r["wave"]]
    result += ["no_archive" if r["overlap"]=="0" else "overlap"]
    if r["wave"]=="ninth" and int(r["shifts"]):
        result.append("shifted")
    return result


def hit(v):
    return int(1<=int(v or 0)<=10)


def summarize():
    receipts = score_index()
    parts = defaultdict(list)
    for unit in ("cases","edits"):
        for r in choice.read(OUT/(unit+".csv")):
            subgroups = groups(r)
            if unit=="edits" and r["role"]=="behavior" and r["wave"]==DEV:
                subgroups.append("behavior")
            for g in subgroups:
                parts[unit,g,r["model"]].append(r)
    results,transitions = [],[]
    for (unit,g,model),rows in parts.items():
        for arm in ALL:
            if arm in rules.MOVED and g not in ("ninth","shifted"):
                continue
            blocks = Counter()
            stats = Counter()
            for r in rows:
                rec = receipts[r["issue"],model,arm]
                before,after = int(r["base"]),int(r[arm] or 0)
                assert (r[arm]=="")== (rec["status"]=="failed")
                net = hit(after)-hit(before)
                stats["failed"] += rec["status"]=="failed"
                stats["active"] += int(rec["promoted"] or 0)>0
                stats["up"] += 0<after<before
                stats["down"] += before>0 and (after>before or after==0)
                stats["wins"] += net>0
                stats["losses"] += net<0
                stats["top1"] += after==1
                stats["top10"] += hit(after)
                stats["rr"] += 1/after if 0<after<=30 else 0
                blocks[r["repo"]] += net
                if net and g in ("transfer","development","behavior","ninth") and (
                    (g=="ninth")== (arm in rules.MOVED)):
                    transitions.append(dict(group=g,unit=unit,model=model,arm=arm,issue=r["issue"],
                                            id=r.get("id",""),before=before,after=after,change=net))
            assert stats["top10"]==sum(hit(r["base"]) for r in rows)+stats["wins"]-stats["losses"]
            results.append(dict(group=g,unit=unit,model=model,arm=arm,n=len(rows),projects=len(blocks),
                **{c:stats[c] for c in "active failed up down top1 top10 wins losses".split()},
                mrr30=round(stats["rr"]/len(rows),7),
                p_project=round(sign(blocks),8) if unit=="cases" else ""))
    save("summary",results)
    save("transitions",transitions)


if __name__=="__main__":
    check_seal(sys.argv[1])
    import subprocess
    subprocess.run(["sha256sum","--quiet","-c",OUT/"additional.sha256"],check=True)
    for name in ("shared.csv","retry.csv","additional.sha256"):
        path = OUT/name
        assert subprocess.check_output(["git","show",sys.argv[1]+":research/graph-atlas/"+str(path)])==path.read_bytes()
    if len(sys.argv)==2:
        assess()
    else:
        assert sys.argv[2:]==["--tables"]
    summarize()
