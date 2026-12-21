"""Audit all cells and target intersections from committed tables, without a compiler."""
import csv
import gzip
import io
import itertools
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "results"
BASE = ROOT / "fifteenth"
GROUPS = ("explicit", "other_visit")
TYPES = ("source", "other_executable", "uncertain")
CONTEXTS = ("static_field","instance_field","static_block","instance_block","other")


def table(p):
    with p.open() as f:
        return list(csv.DictReader(f))


def historical_streams(lab,cases,sites):
    """Compare every site overlap to the original archived P rows in both views."""
    from stored_graphs import streams
    count=0
    by_issue=defaultdict(dict)
    for r in sites:
        by_issue[r["issue"]][int(r["site"])]=r
    for meta,raw in streams(lab,"fifteenth",{(k,"all") for k in cases}):
        rows=by_issue[meta["issue"]]
        observed=[set(),set()]
        for line in io.BytesIO(raw):
            if line.startswith((b"P\t0\t",b"P\t1\t")):
                _,m,i,_,_,point=line.rstrip(b"\n").split(b"\t")
                i=int(i)
                if i in rows:
                    r=rows[i]
                    assert point.startswith(f'{i}@{r["file"]}:{r["line"]}/call/'.encode())
                    observed[int(m)].add(i)
        for j,name in enumerate(("values_seen","receiver_seen")):
            assert observed[j]=={i for i,r in rows.items() if int(r[name])}
        count+=1
    assert count==8
    print("Archived site intersections verified in eight all-root graphs")


def main(folder,lab=None):
    cases={r["issue"] for r in table(ROOT/"transfer/cases.csv")}
    old={r["issue"]:r for r in table(BASE/"graphs.csv") if r["view"]=="all" and r["issue"] in cases}
    metrics=table(folder/"graphs.csv")
    syntax=table(folder/"syntax.csv")
    assert len(syntax)==len(cases) and {r["issue"] for r in syntax}==cases
    targets=table(folder/"targets.csv")
    contexts=table(folder/"contexts.csv")
    cells=table(folder/"cells.csv")
    with gzip.open(folder/"sites.tsv.gz","rt") as f:
        sites=list(csv.DictReader(f,delimiter="\t"))
    with gzip.open(BASE/"targets.tsv.gz","rt") as f:
        edited={(r["issue"],r["method"]) for r in csv.DictReader(f,delimiter="\t") if r["issue"] in cases}
    assert len(cases)==len(metrics)==8 and cases=={r["issue"] for r in metrics}
    assert len(edited)==len(targets)==20 and edited=={(r["issue"],r["method"]) for r in targets}
    assert len(cells)==96 and len(contexts)==40 and len(sites)==len({(r["issue"],r["site"]) for r in sites})
    assert table(folder/"edited-sites.csv")==[r for r in sites if int(r["edited"])]
    assert all(r["issue"] in cases for r in sites)
    # Check every reported callee ID against the complete stored method universe.
    needed={(r["issue"],r["target"]):r["method"] for r in sites}
    distances={}
    for r in targets:
        key=r["issue"],r["id"]
        assert needed.setdefault(key,r["method"])==r["method"]
        distances[key]=(r["values"],r["receiver"])
    with lzma.open(BASE/"methods.tsv.xz","rt") as f:
        reader=csv.reader(f,delimiter="\t")
        header=next(reader)
        assert header[16:18]==["all_values","all_receiver"]
        for r in reader:
            key=r[0],r[1]
            if key in needed:
                assert r[2]==needed.pop(key)
            if key in distances:
                assert tuple(r[16:18])==distances.pop(key)
    assert not needed and not distances
    for case in metrics:
        key=case["issue"]
        ref=old[key]
        for col,val in case.items():
            if col!="repeated":
                assert val==ref[col]
        def stat(col):
            return int(ref[col] or 0)
        def group(rows):
            return [r for r in rows if r["issue"]==key]
        visits={(r["group"],r["target"],int(r["caller"])):int(r["visits"]) for r in group(cells)}
        assert set(visits)==set(itertools.product(GROUPS,TYPES,(0,1)))
        assert all(v>=0 for v in visits.values())
        assert sum(visits.values())==stat("invocations")
        assert sum(visits["explicit",t,b] for t in TYPES for b in (0,1))==stat("scannedSites")
        assert sum(visits["other_visit",t,b] for t in TYPES for b in (0,1))==stat("syntheticSites")
        assert stat("scannedSites")+stat("unvisitedSites")==stat("sourceInvocations")
        for t,full,observed in zip(TYPES,("sourceCalls","otherCalls","uncertainCalls"),
                                  ("siteSource","siteOther","siteUncertain")):
            assert sum(visits[g,t,b] for g in GROUPS for b in (0,1))==stat(full)
            assert sum(visits["explicit",t,b] for b in (0,1))==stat(observed)
        assert sum(visits[g,"source",1] for g in GROUPS)==stat("methodEdges")
        orphan=group(sites)
        explicit=[r for r in orphan if r["group"]=="explicit"]
        audit,=group(syntax)
        assert len(explicit)==int(audit["sites"])==int(audit["agreed"])
        assert int(audit["unparsed"])==int(audit["missing"])==0
        assert int(audit["files"])==len({r["file"] for r in explicit})
        assert int(audit["same_line_excess"])==len(explicit)-len({
            (r["file"],r["line"],r["context"]) for r in explicit})
        assert 0<=int(audit["min_enum"])<=int(audit["max_enum"])<=sum(
            r["context"]=="static_field" for r in explicit)
        assert len(orphan)==stat("sourceCalls")-stat("methodEdges")
        for r in orphan:
            assert int(r["edited"])==int((key,r["method"]) in edited)
            assert int(r["values_seen"])<=int(r["receiver_seen"])<=1
            assert 0<int(r["site"])<=stat("nodes")
            assert (r["context"] in CONTEXTS)==(r["group"]=="explicit")
        for g in GROUPS:
            byid=Counter(s["target"] for s in orphan if s["group"]==g)
            assert sum(byid.values())==visits[g,"source",0]
            assert all(int(r[g+"_absent"])==byid[r["id"]] for r in group(targets))
        assert {r["context"] for r in group(contexts)}==set(CONTEXTS)
        for c in group(contexts):
            rows=[r for r in orphan if r["context"]==c["context"]]
            assert len(rows)==int(c["sites"])
            assert len({r["target"] for r in rows})==int(c["targets"])
            for name,col in (("arguments","arguments"),("returns","returns"),("edited_sites","edited"),
                             ("values_seen","values_seen"),("receiver_seen","receiver_seen"),("deferred","in_lambda")):
                assert int(c[name])==sum(int(r[col]) for r in rows)
            assert int(c["with_transfer"])==sum(bool(int(r["returns"])+int(r["arguments"])) for r in rows)
    if lab is not None:
        historical_streams(lab,cases,sites)
    print("Validated 8 full receipts, 96 cells, 40 context totals and 20 edited methods")
    print("Without a caller",Counter((r["group"],r["context"]) for r in sites))
    print("Edited targets without a caller",Counter((r["issue"],r["target"]) for r in sites if int(r["edited"])))


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    main(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"call-context",
         Path(sys.argv[2]) if len(sys.argv)>2 else None)
