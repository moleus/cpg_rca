"""Offline consistency of public receipts, roots, path steps and registered comparisons."""
from collections import defaultdict
from hashlib import sha256
import json
from whole.fit_audit import ROOT, table, indexed

OUT=ROOT/"witness65"
BASE=ROOT/"anchors60"
WAVES={"SENTRY-1007":"twentyfirst","SENTRY-1265":"twentyfirst",
       "ZEPPELIN-3818":"ninth","SUBMARINE-1124":"twentieth"}


def read(name):
    return table(OUT/(name+".csv"))


def verify():
    assert __debug__
    groups=defaultdict(list)
    for r in read("edge"):
        k=(r.pop("issue"),r.pop("view"),r.pop("path"))
        assert int(r["step"])==len(groups[k])
        groups[k].append(r)
    seeds=defaultdict(dict)
    for r in read("seed"):
        bucket=seeds[r["issue"],r["view"]]
        assert r["node"] not in bucket
        bucket[r["node"]]=r
    for g in read("graph"):
        issue,view=g["issue"],g["view"]
        ref,=[r for r in table(ROOT/WAVES[issue]/"graphs.csv") if r["issue"]==issue and r["view"]==view]
        assert all(g[k]==ref[k] for k in g if k!="receipt")
        for field,col in zip(("log","frame","exact","broad"),("logs","frameCalls","extra_rawLines","extra_rawCalls")):
            assert sum(int(x[field]) for x in seeds[issue,view].values())==int(g[col])
    for r in read("path"):
        k=r["issue"],r["view"],r["path"]
        steps=groups[k]
        assert sha256(json.dumps(steps,sort_keys=True).encode()).hexdigest()==r["path"]
        assert len(steps)==int(r["distance"])+1 and steps[-1]["method"]==r["target"]
        assert steps[0]["node"] in seeds[k[:2]] and steps[0]["rel"]=="root"
        prev=None
        cross=0
        for j,x in enumerate(steps):
            rel=x["rel"]
            if rel=="load":
                assert steps[j-1]["decl"]==x["node"]
            if rel=="store":
                assert steps[j-1]["node"]==x["decl"]
            if rel in ("load","store"):
                prev=None
            if rel=="return":
                prev=x["site"]
                assert prev==steps[j-1]["node"]
            if rel=="argument" and prev:
                assert x["return_site"]==prev!=x["site"] and int(x["site"])>0
                prev=None
                cross+=1
        assert cross==int(r["cross"])
        for kind in ("local","parameter","instance","static"):
            bindings={x["decl"] for x in steps if x["kind"]==kind}|{x["node"] for x in steps if x["op"]==kind}
            assert len(bindings)==int(r[kind])
    seen=set()
    used=set()
    for r in read("route"):
        key=r["issue"],r["view"],r["mode"],r["target"]
        assert key not in seen
        seen.add(key)
        if r["distance"]=="-1":
            assert not r["path"]
            continue
        p=(*key[:2],r["path"])
        used.add(p)
        route=groups[p]
        assert int(r["distance"])==len(route)-1 and route[-1]["method"]==r["target"]
        conflict=any(x["return_site"] for x in route)
        assert conflict==bool(int(r["flags"])&4)
        assert not conflict or key[2].endswith("_plain")
        if "ProdWalk" in key[2]:
            assert all(x["production"]=="1" for x in route)
    assert used==groups.keys() and len(seen)==21*48*2
    for r in read("pool"):
        ref=indexed(table(BASE/(WAVES[r["issue"]]+"-reports.csv")))[r["issue"]]
        for k in ("exact","broad","bridge","repeat","contrast","shift"):
            assert r[k]==ref[k+"N"]
    assert len(read("controls"))==4*7*2*2*2
    for r in read("controls"):
        ranks=[int(pair.split("=")[1]) for pair in r["ranks"].split()]
        assert min(ranks)==int(r["best"]) and int(r["top10"])==int(min(ranks)<=10)
        if r["mode"] in ("line_receiver_plain","method_receiver_plain") and r["cap"]=="24":
            proof=indexed(table(BASE/(WAVES[r["issue"]]+"-proofs.csv")))[r["issue"]]
            assert r["order"]==proof["exact" if r["mode"].startswith("line") else "broad"]
    edits=read("edits")
    new=[r for r in edits if max(int(r["line_24"]),int(r["method_24"]))>0]
    assert len(edits)==21 and len(new)==8 and sum(int(r["selected"]) for r in new)==7
    print("Graph profiles",len(read("graph")),"queries",len(seen),"paths",len(groups),
          "steps incl. roots",sum(map(len,groups.values())),"controls",len(read("controls")))


if __name__=="__main__":
    verify()
