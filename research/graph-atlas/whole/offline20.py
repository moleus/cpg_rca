"""Reproduce the two direct-label Top 10 decisions and published denominators offline."""
from collections import defaultdict
import csv
import hashlib
import lzma
from pathlib import Path
import numpy as np
from whole import order20
from whole.chance20 import chance
from whole.coverage20 import summarize

BASE=order20.ROOT


def table(name):
    with (BASE/(name+".csv")).open() as f:
        return list(csv.DictReader(f))


def keys(name,column="issue"):
    rows=table(name)
    indexed={r[column]:r for r in rows}
    assert len(rows)==len(indexed)
    return indexed


VIEWS=("log","both","error","error_stack","first_line","first_line_stack","last_line","last_line_stack","bracket","bracket_stack","stack_only")


def verify_effects(counts):
    groups={"all":lambda r:True,"multiple":lambda r:int(r["lines"])>1,"audited":lambda r:int(r["audited"]),
            "primary":lambda r:int(r["panel"]),"with_error":lambda r:int(r["errors"]),
            "labeled":lambda r:int(r["gold"]),"without_netbeans":lambda r:r["repo"]!="netbeans"}
    seen=set()
    for r in table("context/effects"):
        group,left,right,metric=(r[c] for c in ("group","base_view","other_view","endpoint"))
        assert (group,left,right,metric) not in seen
        seen.add((group,left,right,metric))
        rows=[t for t in counts.values() if groups[group](t)]
        x=[int(t[left+"_"+metric]) for t in rows]
        y=[int(t[right+"_"+metric]) for t in rows]
        assert [int(r[c]) for c in ("n","projects","base","alternative","lost","gained")]==[
            len(rows),len({t["repo"] for t in rows}),sum(x),sum(y),
            sum(a>b for a,b in zip(x,y)),sum(a<b for a,b in zip(x,y))]
        if metric=="root":
            assert not r["p_project"]
        else:
            assert metric=="path"
            blocks=defaultdict(int)
            for record,a,b in zip(rows,x,y,strict=True):
                blocks[record["repo"]]+=b-a
            if len(blocks)>1:
                totals=[0]
                for d in blocks.values():
                    if d:
                        totals=[value+direction*d for value in totals for direction in (-1,1)]
                p=sum(abs(v)>=abs(sum(blocks.values())) for v in totals)/len(totals)
                assert p==float(r["p_project"])
    assert len(seen)==len(groups)*12*2


def verify_paths(cases,labels,graphs):
    # This file is ordered by context/checks.csv and is independent of the order of the receipts.
    counts=keys("context/cases")
    receipts=keys("context/checks")
    assert counts.keys()==receipts.keys()==cases.keys()
    detail=table("context/edits")
    evidence={(r["issue"],int(r["id"])):r for r in detail}
    assert len(detail)==len(evidence)==111
    original={r["issue"]:r for r in graphs if r["view"]=="all"}
    with lzma.open(BASE/"context/depths.xz","rb") as f:
        for k,r in receipts.items():
            n=int(r["methods"])
            row=counts[k]
            assert n==int(cases[k]["pool"]) and r["original"]==original[k]["sha256"]
            assert r["paths"]==original[k]["parsed"] and len(VIEWS)==int(r["variants"])
            raw=f.read(4+(4+n)*len(VIEWS))
            assert hashlib.sha256(raw).hexdigest()==r["depths"]
            assert int.from_bytes(raw[:4],"big")==n
            direct=[int(r["id"]) for r in labels[k]]
            for j,name in enumerate(VIEWS):
                start=4+(4+n)*j
                size=int.from_bytes(raw[start:start+4],"big")
                depth=np.frombuffer(raw,"i1",count=n,offset=start+4)
                positive=depth>0
                assert np.all((depth==-1)|(positive&(depth<=24)))
                assert size or not positive.any()
                assert int(row[name+"_root"])==int(size>0) and int(row[name+"_seeds"])==size
                assert int(positive.sum())==int(row[name+"_reachable"])
                visible=0
                for i,item in zip(direct,labels[k],strict=True):
                    value=int(depth[i-1])
                    assert value==int(evidence[k,i][name])
                    if name=="both":
                        d=int(item["deep_receiver"])
                        assert value==(d if d<=24 else -1)
                    visible+=value>0
                assert visible==int(row[name+"_labels"])
                assert int(visible>0)==int(row[name+"_path"])
            assert cases[k]["full_path"]==row["both_path"]
        assert not f.read(1)
    verify_effects(counts)
    print("verified",len(VIEWS)*len(cases),"unranked context vectors, including stack-only controls")


def verify():
    assert __debug__
    seal=(BASE/"seal.sha256").read_text().splitlines()
    assert len(seal)==2 and len({line.split("  ",1)[1] for line in seal})==2
    for line in seal:
        digest,name=line.split("  ",1)
        assert Path(name) in {BASE/"receipts.csv",BASE/"body.csv"}
        assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==digest
    order20.verify(order20.OUT)
    cases=keys("evaluation/cases")
    labels=defaultdict(list)
    for r in table("evaluation/edits"):
        labels[r["issue"]].append(r)
    elig=keys("eligibility")
    roots=keys("root-counts")
    graphs=table("graphs")
    check=keys("boundaries")
    with Path("results/twentieth-overlap.csv").open() as f:
        overlap={r["issue"]:r for r in csv.DictReader(f)}
    assert overlap.keys()==cases.keys()
    with Path("results/twentieth-families.csv").open() as f:
        families={r["repo"]:r["audited_separate"]=="1" for r in csv.DictReader(f)}
    assert len(cases)==len(elig)==len(check)==39 and set(labels)<=cases.keys()
    assert sum(map(len,labels.values()))==111
    summaries=keys("evaluation/summary","group")
    grouped=defaultdict(list)
    with lzma.open(order20.OUT,"rb") as f:
        for reg,alt in order20.records():
            k=reg["issue"]
            r=cases[k]
            assert check[k]["agree"]=="1" and int(check[k]["both"])==len(labels[k])==int(r["gold"])
            m,n=int(reg["methods"]),int(reg["pool"])
            assert n==m==int(r["pool"])
            depth=np.frombuffer(f.read(8*m),"<i4").reshape(2,m)
            attrs=np.frombuffer(f.read(n),"u1")
            rank=[np.frombuffer(f.read(4*n),"<i4") for _ in range(2)]
            hits=[]
            for item in labels[k]:
                i=int(item["id"])-1
                assert 0<=i<m
                assert (attrs[i]>>2)==int(item["production"]) and (attrs[i]&3)==int(item["role"])
                assert [int(item[c]) for c in ("deep_bothcall","deep_receiver")]==depth[:,i].tolist()
                assert [int(item[c]) for c in ("registered","distant")]==[int(x[i]) for x in rank]
                hits.append(i)
            assert len(hits)==len(set(hits))
            status=[]
            for col,pos in zip(("registered","distant"),rank,strict=True):
                best=min((int(pos[i]) for i in hits),default=0)
                assert best==int(r[col]) and int(np.count_nonzero(pos<=best))==best
                status.append(int(0<best<=10))
            d=min((depth[0,i] for i in hits if depth[0,i]>0),default=-1)
            assert d==int(r["deep_bothcall"])
            assert r["repo"]==elig[k]["repo"]==roots[k]["repo"]==overlap[k]["repo"]
            assert not any(overlap[k][x] for x in ("raw","words","source","within_raw","within_words","within_source"))
            strict=elig[k]["clean"]==elig[k]["strict"]=="1" and elig[k]["frame_gold"]=="0"
            assert int(r["primary"])==strict
            separate=families[r["repo"]]
            primary=separate and strict and d not in (1,2)
            assert int(r["panel"])==primary
            groups=dict(primary=primary,far=primary and d>=3,no_path=primary and d<0,
                        strict_audited=separate and strict,strict_all=strict,
                        all_audited=separate,related=not separate,all=True)
            for name,keep in groups.items():
                if keep:
                    grouped[name].append((r["repo"],*status,chance(n,len(hits))))
        assert not f.read(1)
    probabilities=keys("evaluation/chance","group")
    for name in ("primary","far","no_path","strict_audited","strict_all","all_audited","related","all"):
        records=grouped[name]
        r=summaries[name]
        assert int(r["n"])==len(records) and len({p for p,*_ in records})==int(r["projects"])
        a=sum(x for _,x,y,z in records)
        b=sum(y for _,x,y,z in records)
        assert (a,b)==(int(r["base"]),int(r["alternative"]))
        assert sum(x>y for _,x,y,z in records)==int(r["lost"])
        assert sum(x<y for _,x,y,z in records)==int(r["gained"])
        assert r["pass80"]==(str(int(5*b>=4*len(records))) if records else "")
        if name in probabilities and records:
            assert abs(sum(z for _,x,y,z in records)-float(probabilities[name]["expected_top10"]))<1e-12
        if name in ("primary","strict_audited","all"):
            print(name,len(records),a,b)
    for view in ("prior","all"):
        s=summarize([g for g in graphs if g["view"]==view])
        ref=next(r for r in table("coverage") if r["view"]==view and r["group"]=="all")
        assert all(int(ref[k])==v for k,v in s.items())
    verify_paths(cases,labels,graphs)
    print("verified all published direct labels, eligibility joins and worst tied positions")


if __name__=="__main__":
    verify()
