"""Offline cross-check of published receipts. Python standard library, no issue bodies."""
from collections import Counter,defaultdict
from hashlib import sha256
from itertools import product
from pathlib import Path
import csv
import gzip
import lzma
import math
import subprocess
import sys

BASE=Path(__file__).resolve().parents[1]
OUT=BASE/"whole/results/nineteenth"
PRIMARY="mass_agreement"


def table(name,folder=OUT):
    with (folder/(name+".csv")).open() as f:
        return list(csv.DictReader(f))


def keys(name,*fields):
    rows=table(name)
    keyed={tuple(r[c] for c in fields) if fields else r["issue"]:r for r in rows}
    assert len(keyed)==len(rows)
    return keyed


def test_sign(rows,delta,record):
    blocks=Counter()
    for r in rows:
        blocks[r["repo"]]+=delta(r)
    if len(blocks)<2:
        assert record==""
        return
    observed=abs(sum(blocks.values()))
    v=[b for b in blocks.values() if b]
    count=0
    for signs in product([-1,1],repeat=len(v)):
        count+=abs(sum(s*x for s,x in zip(signs,v)))>=observed
    assert float(record)==count/2**len(v)


def cohorts(cases):
    expected={r["prefix"]:r["scope"] for r in table("next-projects",BASE/"results")}
    assert len(expected)==32
    old=table("nineteenth-legacy-pairs",BASE/"results")
    official=table("nineteenth-pairs",BASE/"results")
    assert len(old)==5 and len(official)==65
    masks=keys("masks")
    assert cases.keys()==masks.keys()=={r["issue"] for r in official+old}
    for r in official+old:
        k=r["issue"]
        c=cases[k]
        family="legacy" if r in old else "separate" if expected[k.split("-")[0]]=="separate" else "related"
        assert c["family"]==family==masks[k]["family"] and r["repo"]==c["repo"]
        clean=k!="XBEAN-190"
        primary=clean and c["strict"]=="1" and c["frame_gold"]=="0"
        assert int(c["clean"])==clean and int(c["primary"])==primary==int(masks[k]["primary"])
        assert int(c["unique"])==(primary and k not in {"ARROW-401","ARROW-402"})
    assert Counter(c["family"] for c in cases.values())==dict(separate=45,related=20,legacy=5)


def verify_inputs():
    lock=BASE/"results/nineteenth-lock.sha256"
    assert sha256(lock.read_bytes()).hexdigest()=="a828ab545b96b3d40e78ca1d19d28f7b0d070c48dcaa6604d25b65701ebd93da"
    assert len(lock.read_text().splitlines())==66
    for path in (lock,OUT/"export.sha256",OUT/"engine.sha256",OUT/"seal.sha256"):
        for line in path.read_text().splitlines():
            sig,name=line.split("  ",1)
            assert sha256((BASE/name).read_bytes()).hexdigest()==sig,name
    p=keys("parser")
    source=keys("source-content")
    graph=keys("graphs","issue","view")
    stream=keys("streams","issue","view")
    assert len(p)==len(source)==70 and len(graph)==len(stream)==140
    assert sum(int(x["stock_failure"]) for x in p.values())==9
    for (k,v),r in graph.items():
        assert r["parsed"]==source[k]["paths"]==p[k]["files"]
        assert stream[k,v].items()<=r.items()
        for f in ("digest","methods","nodes","edges","diagnostics","sourceInvocations","unvisitedSites"):
            assert r[f]==graph[k,"prior"][f]
    inventory=defaultdict(dict)
    for r in table("pathmass"):
        k=r["issue"]
        assert r["graph"]==graph[k,"all"]["digest"] and r["compressed"]==graph[k,"all"]["sha256"]
        assert r["parser"]==p[k]["parser"] and r["channel"] not in inventory[k]
        assert int(r["owners"])==int(r["zero"])+int(r["nonzero"])
        assert abs(sum(float(r[c]) for c in ("saved","stopped","residual"))-int(int(r["seeds"])>0))<=1e-8
        inventory[k][r["channel"]]=r
    assert inventory.keys()==source.keys()
    for k,q in inventory.items():
        assert set(q)=={"exact","wide","call"}
        assert all(r["order"]==q["exact"]["order"] for r in q.values())
    return inventory


def verify_results():
    inventory=verify_inputs()
    c=keys("evaluation/cases")
    cohorts(c)
    predictions=keys("predictions","issue","model")
    top=keys("ranks","issue","model")
    outcomes=keys("evaluation/ranks","issue","model")
    edits=defaultdict(list)
    for r in table("evaluation/edits"):
        edits[r["issue"]].append(r)
    models={m for k,m in predictions}
    assert len(predictions)==len(outcomes)==len(top)==980 and len(models)==14
    labels=defaultdict(set)
    with gzip.open(OUT/"targets.tsv.gz","rt") as f:
        for r in csv.DictReader(f,delimiter="\t"):
            labels[r["issue"]].add(r["method"])
    from itertools import groupby
    with lzma.open(OUT/"methods.tsv.xz","rt") as f:
        rows=csv.reader(f,delimiter="\t")
        assert next(rows)[:3]==["issue","id","method"]
        for k,it in groupby(rows,lambda r:r[0]):
            order=sha256()
            ids=set()
            target=defaultdict(list)
            for r in it:
                order.update(("\t".join(r[:3])+"\n").encode())
                assert r[1] not in ids
                ids.add(r[1])
                if r[2] in labels[k]:
                    target[r[2]].append(r[1])
            actual={v[0] for v in target.values() if len(v)==1}
            assert len(ids)==int(c[k]["pool"]) and len(labels[k])==int(c[k]["gold"])
            assert actual=={r["id"] for r in edits[k]} and len(actual)==len(edits[k])==int(c[k]["mapped"])
            assert order.hexdigest()==inventory.pop(k)["call"]["order"]
            for m in models:
                d=predictions[k,m]
                t=top[k,m]
                outcome=outcomes[k,m]
                assert d["candidate_order"]==order.hexdigest() and int(d["pool"])==len(ids)
                rank=min((int(v[m]) for v in edits[k]),default=0)
                assert rank==int(c[k][m])==int(outcome["rank"])
                if rank:
                    assert int(outcome["ahead"])+int(outcome["tied"])==rank<=len(ids)
                exact=set(t["top10"].split())
                assert exact<=ids and len(exact)<=10
                assert {r["id"] for r in edits[k] if 0<int(r[m])<=10}==actual & exact
                assert int(outcome["top10"])==bool(actual & exact)
                if len(ids)>=10:
                    assert len(exact)==(10 if int(d["ahead"])+int(d["tied"])==10 else int(d["ahead"]))
    assert not inventory
    summaries=keys("evaluation/summary","family","group","model")
    for family in ("separate","related","legacy"):
        group=[r for r in c.values() if r["family"]==family]
        primary=[r for r in group if r["primary"]=="1"]
        for name,subset in dict(intake=group,primary=primary,
                  outside=[r for r in primary if int(r["outside"])],
                  unique=[r for r in primary if int(r["unique"])],
                  no_arrow_pair=[r for r in primary if r["issue"] not in {"ARROW-401","ARROW-402"}],
                  far=[r for r in primary if int(r["call_distance"])>=3],
                  no_path=[r for r in primary if int(r["call_distance"])<0]).items():
            for model in models:
                row=summaries[family,name,model]
                n=len(subset)
                def delta(r):
                    return int(0<int(r[model])<=10)-int(0<int(r["registered"])<=10)
                changes=[delta(r) for r in subset]
                hits=sum(0<int(r[model])<=10 for r in subset)
                assert int(row["reports"])==n and int(row["hits"])==hits
                assert (row["need"]==str(math.ceil(n*.8))) if n else row["need"]==row["fraction"]==""
                assert int(row["gains"])==changes.count(1) and int(row["losses"])==changes.count(-1)
                if model==PRIMARY:
                    test_sign(subset,delta,row["p_project"])
    evidence=table("evidence/coverage")
    assert len(evidence)==70
    for r in table("evidence/effects"):
        group=[d for d in evidence if d["family"]==r["family"] and (r["group"]=="all" or int(d["labeled"]))]
        key=r["cut_name"]+"_"+r["endpoint"]
        baseline="full_"+r["endpoint"]
        def difference(d):
            return int(d[key])-int(d[baseline])
        assert len(group)==int(r["n"]) and sum(int(d[key]) for d in group)==int(r["cut"])
        assert sum(difference(d)==-1 for d in group)==int(r["lost"])
        assert sum(difference(d)==1 for d in group)==int(r["gained"])
        test_sign(group,difference,r["p_project"])
    result=subprocess.check_output([sys.executable,str(BASE/"whole/stages19.py")])
    assert result==(OUT/"stages.csv").read_bytes()
    print("70 cases, 140 graphs, 210 channels and 980 rankings verified")


if __name__=="__main__":
    assert __debug__
    verify_results()
