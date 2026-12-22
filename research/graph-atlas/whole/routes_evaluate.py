"""Reconstruct scores from published receipts before opening historical edit tables."""
import csv
import gzip
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from fourteenth_tables import sign
from routes_seal import ARMS, BASES, LINE, OUT, RESULTS, WAVES, batches, keyed, read, sha, write

FILES = ("inventory","witnesses","candidates","accepted","scores")


def published(commit,folder,names):
    assert len(commit)==40 and all(c in "0123456789abcdef" for c in commit)
    subprocess.run(["git","merge-base","--is-ancestor",commit,"HEAD"],check=True)
    for name in names:
        path = folder/(name+".csv")
        content = subprocess.check_output(["git","show",commit+":research/graph-atlas/whole/results/"+folder.name+"/"+path.name])
        assert content==path.read_bytes()


def checked(base,ids,r):
    assert base.shape==(len(ids),) and np.isfinite(base).all()
    marked = set(r["ids"].split())
    assert len(marked)==int(r["promoted"])
    if marked:
        unique,order,sizes = np.unique(-base,return_inverse=True,return_counts=True)
        tier = np.array([i in marked for i in ids])
        assert tier.sum()==len(marked)
        vec = len(ids)*tier-sizes.cumsum()[order]
    else:
        vec = base
    assert sha(vec.astype("<f8").tobytes())==r["scores"]
    cutoff = np.sort(vec)[-10] if len(vec)>=10 else -np.inf
    assert int(r["ahead"])==(vec>cutoff).sum() and int(r["tied"])==(vec==cutoff).sum()
    assert float(r["cutoff"])==cutoff
    return vec


def replay(cache,collect=False):
    data = keyed(OUT/"candidates.csv")
    observations = keyed(LINE/"sources.csv")
    scores = {(r["issue"],r["model"],r["arm"]):r for r in read(OUT/"scores.csv")}
    assert len(data)==238 and len(scores)==len(data)*len(ARMS)*2
    for w in WAVES:
        keys = {k for k,v in data.items() if v["wave"]==w}
        for k,rows in batches(w,keys):
            s = data.pop(k)
            assert sha("".join("\t".join(r[:3])+"\n" for r in rows).encode())==s["candidate_order"]
            ids = [r[1] for r in rows]
            assert len(ids)==len(set(ids))==int(s["pool"])
            with np.load(cache/w/(k+".npz"),allow_pickle=False) as f:
                for m in BASES:
                    base = f[m]
                    vs = {a:checked(base,ids,scores.pop((k,m,a))) for a in ARMS}
                    if collect:
                        yield k,w,observations[k]["repo"],m,rows,vs
                    del vs
        print("checked",w,flush=True)
    assert not scores and not data


def summaries(cases,edits,metrics,arms):
    rows = defaultdict(list)
    for unit,items in (("reports",cases),("edits",edits)):
        for r in items:
            if r["wave"]=="seventeenth":
                groups = ["development" if r.get("view","all")=="all" else "behavior"]
                if unit=="edits" and r["role"]=="behavior":
                    groups.append("behavior")
            else:
                groups = ["transfer",r["wave"],"overlap" if int(r["overlap"]) else "no_archive"]
                if r["wave"]=="ninth" and int(r["shifts"]):
                    groups.append("shifted")
            for group in groups:
                rows[unit,group,r["model"]].append(r)
    for (unit,g,m),part in sorted(rows.items()):
        for a in arms:
            projects = Counter()
            values = Counter()
            active = set()
            rr = 0.
            for r in part:
                k = r["issue"]
                old,new = r["base"],r[a]
                if int(metrics[k,m,a]["promoted"]):
                    active.add(k)
                h0,h1 = 0<old<=10,0<new<=10
                projects[r["repo"]]+=int(h1)-int(h0)
                values["wins"]+=h1 and not h0
                values["losses"]+=h0 and not h1
                values["up"]+=0<new<old
                values["down"]+=0<old<new
                values["top1"]+=new==1
                values["top10"]+=h1
                rr+=1/new if 0<new<=30 else 0
            yield dict(unit=unit,group=g,model=m,arm=a,n=len(part),projects=len(projects),
                       active_reports=len(active),**values,mrr30=round(rr/len(part),9),p_project=sign(projects))


def assess(cache):
    # This first pass ends before any label file is opened.
    assert not list(replay(cache))
    print("ALL_VECTORS_VERIFIED",flush=True)
    overlap = {(r["wave"],r["issue"]):r["any"] for r in read(RESULTS.parents[1]/"results/archive-cases.csv")}
    roles = {(r["issue"],r["id"]):r["role"] for r in read(RESULTS.parents[1]/"results/seventeenth-roles.csv")}
    archived = {(r["issue"],r["id"],r["model"]):r for r in read(LINE/"edits.csv")}
    metrics = {(r["issue"],r["model"],r["arm"]):r for r in read(OUT/"scores.csv")}
    shifts = keyed(RESULTS/"ninth/observations-build.csv")
    targets = defaultdict(set)
    for w in WAVES:
        with gzip.open(RESULTS/w/"targets.tsv.gz","rt") as f:
            for r in csv.DictReader(f,delimiter="\t"):
                targets[w,r["issue"]].add(r["method"])
    cases,edits,changes = [],[],[]
    for k,w,repo,m,rows,vs in replay(cache,True):
        counts = Counter(r[2] for r in rows)
        base = dict(wave=w,issue=k,repo=repo,model=m,shifts=shifts[k]["shifts"] if w=="ninth" else "",overlap=overlap[w,k] if w!="seventeenth" else "")
        found = []
        for i,row in enumerate(rows):
            if counts[row[2]]!=1 or row[2] not in targets[w,k]:
                continue
            idx = row[1]
            r = dict(**base,id=idx,role=roles.get((k,idx),""))
            for arm,v in vs.items():
                rank = int((v>=v[i]).sum())
                r[arm] = rank
                tier = set(metrics[k,m,arm]["ids"].split())
                if tier:
                    better = sum(vs["base"][j]>=vs["base"][i] for j,t in enumerate(rows) if t[1] in tier)
                    assert rank==(better if idx in tier else len(tier)+r["base"]-better)
            ref = archived.pop((k,idx,m))
            assert int(ref["base"])==r["base"] and ref["role"]==r["role"] and ref["overlap"]==base["overlap"]
            edits.append(r)
            found.append(r)
        assert len(found)==len(targets[w,k])
        for view in (("all","behavior") if w=="seventeenth" else ("all",)):
            chosen = [r for r in found if view=="all" or r["role"]==view]
            item = dict(**base,view=view,keys=len(chosen))
            for arm in ARMS:
                item[arm] = min((r[arm] for r in chosen),default=0)
                if item[arm]!=item["base"]:
                    changes.append(dict(**base,view=view,arm=arm,before=item["base"],after=item[arm],
                                        delta10=int(0<item[arm]<=10)-int(0<item["base"]<=10)))
            cases.append(item)
    assert not archived and len(cases)==496 and len(edits)==2102
    tables = list(summaries(cases,edits,metrics,ARMS))
    old = {(r["unit"],r["group"],r["model"]):r for r in read(LINE/"summary.csv") if r["arm"]=="base"}
    for r in tables:
        if r["arm"]=="base":
            ref = old["cases" if r["unit"]=="reports" else "edits",r["group"],r["model"]]
            assert all(int(ref[c])==r[c] for c in ("n","projects","top1","top10"))
            assert abs(float(ref["mrr30"])-r["mrr30"])<1e-5
    for name,rows in (("cases",cases),("edits",edits),("changes",changes),("summary",tables)):
        write(OUT/(name+".csv"),rows)
    print("checked",len(edits),len(cases),len(changes),len(tables))


if __name__=="__main__":
    assert __debug__ and len(sys.argv)==3
    published(sys.argv[2],OUT,FILES)
    assess(Path(sys.argv[1]))
