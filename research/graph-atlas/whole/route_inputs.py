"""Audit the archived excerpts against the 5,165-case catalogue. No raw text."""
import csv
import io
import sys
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np

from fourteenth_tables import sign
from stored_graphs import read, write, RESULTS, sha

ZIP = "d7d94e20ce395055a528d9df5c28c69b02ddda679e448c994466187e82de0e2c"
CAT = "e60a9c129ddd7e41da05ffca324a6d9e1af97694658d94c199236cd80b95191a"


def read_sources(snapshot,catalog):
    assert sha(snapshot.read_bytes())==ZIP and sha(catalog.read_bytes())==CAT
    with zipfile.ZipFile(snapshot) as z:
        assert z.testzip() is None
        for line in z.read("SHA256SUMS").decode().splitlines():
            h,n = line.split(maxsplit=1)
            assert sha(z.read(n.removeprefix("./")))==h

        def table(name):
            return list(csv.DictReader(io.StringIO(z.read(name+".csv").decode("utf-8-sig"))))
        a,s,ob = table("cases"),table("screen"),table("boutique")
    b = read(catalog)
    for n,rows in ((1482,a),(5165,b)):
        assert len(rows)==len({r["issue"] for r in rows})==len({r["fix"] for r in rows})==n
    screen = {r["issue"]:r for r in s}
    assert len(screen)==len(a)==len(s) and len(ob)==30
    assert all(int(screen[r["issue"]]["messages"])==int(r["n"]) for r in a)
    stack = {r["case"]:r for r in read(RESULTS/"service-quality/stack-counts.csv")}
    assert {r["case"] for r in ob}==stack.keys() and len({r["scenario"] for r in stack.values()})==10
    for field in ("logs","all","scoped"):
        print(field,sum(int(r[field])==1 for r in ob),round(sum(1/int(r[field]) for r in ob)/len(ob),6))
    return a,b,screen


def assess(a,b,screen):
    out = []

    def store(group,field,rows,test):
        out.append(dict(group=group,field=field,n=len(rows),count=sum(int(bool(test(x))) for x in rows)))
    store("archive","one_message",a,lambda r:int(r["n"])==1)
    store("archive","one_logging_method",a,lambda r:int(r["sites"])==1)
    store("archive","stack_flag",a,lambda r:r["stack_report"]=="1")
    for field in ("amb_method","amb_location"):
        store("archive",field,a,lambda r:int(screen[r["issue"]][field]))
    store("catalog","one_message",b,lambda r:int(r["log_lines"])==1)
    store("catalog","audited",b,lambda r:r["audited"]=="1")
    audited = [r for r in b if r["audited"]=="1"]
    for field in ("frames","causes","clipped","gap","omit"):
        store("audited",field,audited,lambda r:int(r[field]))
        assert all(r[field]=="" for r in b if r["audited"]=="0")
    lookup = {r["issue"]:r for r in b}
    store("archive","also_in_catalog",a,lambda r:r["issue"] in lookup)
    joined = [(r,lookup[r["issue"]]) for r in a if r["issue"] in lookup and
              r["fix"]==lookup[r["issue"]]["fix"] and r["base"]==lookup[r["issue"]]["parent"]]
    assert all(s["audited"]=="1" for r,s in joined)
    store("archive","same_issue_parent_fix",a,lambda r:r["issue"] in {s["issue"] for s,t in joined})
    for compare,test in (("equal",lambda a,b:a==b),("archive_more",lambda a,b:a>b),
                         ("catalog_more",lambda a,b:a<b)):
        store("joined",compare,joined,lambda pair:test(int(pair[0]["n"]),int(pair[1]["log_lines"])))
    store("joined","equal_to_distinct",joined,lambda t:int(t[0]["n"])==int(t[1]["unique"]))
    store("joined","equal_only_after_dedup",joined,
          lambda t:int(t[0]["n"])==int(t[1]["unique"])!=int(t[1]["log_lines"]))
    for flag in (0,1):
        for frames in (0,1):
            store("joined",f"flag_{flag}_frames_{frames}",joined,
                  lambda pair:int(pair[0]["stack_report"])==flag and (int(pair[1]["frames"])>0)==frames)
    pairs = []
    for group,part in (("all",a),("same_revision",[r for r,s in joined]),
                       ("same_count",[r for r,s in joined if int(r["n"])==int(s["log_lines"])]),
                       ("different_count",[r for r,s in joined if int(r["n"])!=int(s["log_lines"])]),
                       ("same_flag",[r for r,s in joined if int(r["stack_report"])==(int(s["frames"])>0)]),
                       ("different_flag",[r for r,s in joined if int(r["stack_report"])!=(int(s["frames"])>0)])):
        changes = Counter()
        base = test = gain = loss = 0
        for r in part:
            h0,h1 = (0<int(r[c])<=10 for c in ("orig_simple","orig_full"))
            base+=h0
            test+=h1
            gain+=h1 and not h0
            loss+=h0 and not h1
            changes[r["p"]]+=int(h1)-int(h0)
        pairs.append(dict(group=group,n=len(part),projects=len(changes),simple=base,full=test,
                          gain=gain,loss=loss,p_project=sign(changes)))
    assert pairs[0]["simple"]==343 and pairs[0]["full"]==346
    write(RESULTS/"routes/input-audit.csv",out)
    write(RESULTS/"routes/input-strata.csv",pairs)


def contrasts(folder):
    assert sha((folder/"jira/ranks.csv").read_bytes())=="879f14130f1b659a3f982bbdceaf4135a6f9798fc7120a8d3c7fbb9c49251587"
    assert sha((folder/"rpc/loss.csv").read_bytes())=="2ae93928c4f13a17e525d57e567e77fef4d5df6baba8c9b34169b0a585eb22dd"
    jira = read(folder/"jira/ranks.csv")
    service = read(folder/"rpc/loss.csv")
    assert len({r["issue"] for r in jira})==len(jira)==2060
    assert len({r["case"] for r in service})==len(service)==360
    results = []
    for label,rows,key,top,comparisons in (
        ("file",jira,"repo",10,[("selected",f) for f in
             ("first","uncapped","plus_frame","plus_throw","diagnostic","sham")]+[("sham","plus_frame")]),
        ("service",service,"scenario",1,[("actual",f) for f in
             ("first_line","no_pre","error_only","limit64","limit128","limit512","limit2000")])):
        groups = sorted({r[key] for r in rows})
        n = len(groups)
        draws = np.random.default_rng(41127).multinomial(n,[1/n]*n,20000)
        size = np.array([sum(r[key]==g for r in rows) for g in groups])
        for a,b in comparisons:
            differences = Counter()
            hit_a = hit_b = gain = loss = 0
            for r in rows:
                x,y = (0<int(r[c])<=top for c in (a,b))
                hit_a+=x
                hit_b+=y
                gain+=y and not x
                loss+=x and not y
                differences[r[key]]+=int(y)-int(x)
            z = np.array([differences[g] for g in groups])
            assert gain-loss==hit_b-hit_a==z.sum()
            lo,hi = np.quantile(100*(draws@z)/(draws@size),[.025,.975])
            results.append(dict(unit=label,top=top,n=len(rows),blocks=n,reference=a,alternative=b,
                before=hit_a,after=hit_b,gain=gain,loss=loss,delta_pp=round(100*z.sum()/len(rows),5),
                low_pp=round(lo,5),high_pp=round(hi,5),p_block=sign(differences),
                omit_min=min(z.sum()-z),omit_max=max(z.sum()-z)))
    write(RESULTS/"routes/input-cuts.csv",results)


if __name__=="__main__":
    assert __debug__ and len(sys.argv)==3
    assess(*read_sources(*map(Path,sys.argv[1:])))
    contrasts(Path(sys.argv[2]).parent)
