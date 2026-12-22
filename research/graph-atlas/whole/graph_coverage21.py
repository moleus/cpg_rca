"""Cross-check both complete views independently of ranks and evaluation tables."""
from collections import Counter
import sys
from pathlib import Path
from whole.fit_audit import ROOT,table,indexed,save

OUT=ROOT/"twentyfirst"
FIELDS=("parsed methods boundMethods nodes edges methodEdges syntax diagnostics sourceInvocations siteSource "
        "siteOther siteUncertain unvisitedSites boundAccess unboundAccess varSyntax varUnbound_read varUnbound_write "
        "varMapped_local varMapped_parameter varMapped_static varMapped_instance varMapped_other "
        "varExtra_local varExtra_parameter varExtra_static varExtra_instance").split()
FIELDS+=[f"var_{scope}_{state}" for scope in ("local","parameter","field")
         for state in ("syntax","mapped","unbound","missing","ambiguous")]
FIELDS+=[f"varAccess_{scope}_{op}" for scope in ("local","parameter","static","instance","other")
         for op in ("read","write")]
OBS=("anchors stack lines logs logMethods logOwners logWithoutCall frameMethods frameCalls exactFrameNodes "
     "extra_deep_receiver_roots extra_deep_receiver_nodes extra_deep_bothcall_roots extra_deep_bothcall_nodes "
     "extra_deep_values_roots extra_deep_values_nodes").split()


def counts(row):
    d=Counter({c:int(row.get(c) or 0) for c in FIELDS+OBS})
    assert min(d.values())>=0
    assert d["boundMethods"]<=d["methods"]
    assert d["sourceInvocations"]==sum(d[k] for k in ("siteSource","siteOther","siteUncertain","unvisitedSites"))
    assert d["varSyntax"]==sum(d["var_"+s+"_syntax"] for s in ("local","parameter","field"))
    for s in ("local","parameter","field"):
        assert d["var_"+s+"_syntax"]==sum(d["var_"+s+"_"+v] for v in ("unbound","mapped","missing","ambiguous"))
    assert sum(d[k] for k in d if k.startswith("varMapped_"))==sum(d["var_"+s+"_mapped"] for s in ("local","parameter","field"))
    assert d["boundAccess"]==sum(d[k] for k in d if k.startswith("varAccess_"))
    assert d["unboundAccess"]==d["varUnbound_read"]+d["varUnbound_write"]
    assert d["edges"]==sum(int(v or 0) for k,v in row.items() if k.startswith("edge_"))
    return d


def checkpoint(file):
    rows=table(OUT/file)
    data={(r["issue"],r["view"]):r for r in rows}
    keys=indexed(table(OUT/"source-content.csv"))
    assert len(rows)==len(data)==356 and data.keys()=={(k,v) for k in keys for v in ("all","prior")}
    for k,p in keys.items():
        a,b=data[k,"all"],data[k,"prior"]
        for r in (a,b):
            assert all(p[f]==r[f] for f in ("parent","repo","paths","manifest"))
            if not int(r["complete"]):
                assert not r["methods"] and not r["sha256"]
                continue
            assert len(r["digest"])==len(r["sha256"])==64
            assert sum(int(r[f]) for f in ("siteSource","siteOther","siteUncertain","unvisitedSites"))==int(r["sourceInvocations"])
        if int(a["complete"]) and int(b["complete"]):
            assert all(a[c]==b[c] for c in a if c not in ("roots_sha256","sha256","view"))
    print(file,sum(int(r["complete"]) for r in rows),"verified streams")
    return data


def main():
    current=checkpoint("checkpoint_full.csv")
    assert all(int(r["complete"]) for r in current.values())
    for file in sorted(OUT.glob("checkpoint_batch*.csv")):
        for i,r in checkpoint(file.name).items():
            if int(r["complete"]):
                assert current[i]==r
    graphs={(r["issue"],r["view"]):r for r in table(OUT/"graphs.csv")}
    streams={(r["issue"],r["view"]):r for r in table(OUT/"streams.csv")}
    files=indexed(table(OUT/"file-graph.csv"))
    roots=indexed(table(OUT/"root-counts.csv"))
    quality=indexed(table(OUT/"quality.csv"))
    assert streams.keys()==graphs.keys()==current.keys()
    assert files.keys()==roots.keys()==quality.keys()=={k for k,v in graphs}
    child=table(OUT/"modules.csv")
    sub=table(Path("results/twentyfirst-modules.csv"))
    assert len(child)==len(sub)==2
    for m,p in zip(child,sub,strict=True):
        assert all(m[k]==p[k] for k in ("issue","path","parent","host"))
        assert m["manifest"]==p["java_manifest_sha256"] and int(m["complete"])==1
        assert m["host"]==files[m["issue"]]["parent"] and m["paths"]==p["regular_java"]
    records=[]
    for k in sorted(roots):
        f,r,q=files[k],roots[k],quality[k]
        two=[]
        for v in ("prior","all"):
            g=graphs[k,v]
            assert all(g[c]==val for c,val in streams[k,v].items())
            assert all((g.get(c) or "0")==val for c,val in current[k,v].items() if c not in ("complete","paths"))
            d=counts(g)
            assert f["cpg"]==g["digest"] and f["methods"]==g["methods"] and f["java"]==g["parsed"]
            assert f["repo"]==g["repo"]==q["repo"]==r["repo"]
            assert r["parent"]==g["parent"]==f["parent"]
            nlog,nstack,nline=(int(r[x]) for x in ("logger","stack","frames"))
            assert (d["anchors"],d["stack"],d["lines"])==((nlog,nstack,nline) if v=="all" else (min(6,nlog),min(10,nstack),0))
            two.append(d)
        p,a=two
        assert all(p[c]==a[c] for c in FIELDS)
        obs={v+"_"+name:d[name] for v,d in (("prior",p),("all",a)) for name in OBS}
        for v,d in (("prior",p),("all",a)):
            log=bool(d["logs"])
            frame=bool(d["frameCalls"])
            for name,flag in (("log",log),("frame",frame),("any",log or frame),("frame_only",frame and not log),
                              ("log_only",log and not frame),("both",log and frame),("exact",d["exactFrameNodes"]>0),
                              ("log_method",d["logMethods"]>0),("frame_method",d["frameMethods"]>0),
                              ("any_method",d["logMethods"]>0 or d["frameMethods"]>0)):
                obs[v+"_has_"+name]=int(flag)
        records.append(dict(issue=k,repo=f["repo"],**{c:a[c] for c in FIELDS},**obs))
    save(OUT/"graph-coverage.csv",records)
    summary=[]
    for name in ["all",*sorted({r["repo"] for r in records})]:
        rows=[r for r in records if name=="all" or r["repo"]==name]
        summary.append(dict(repo=name,n=len(rows),**{c:sum(r[c] for r in rows) for c in list(records[0])[2:]}))
    save(OUT/"graph-projects.csv",summary)
    assert summary[0]["parsed"]==92450
    print("full graph coverage",len(records),"methods",summary[0]["methods"])


if __name__=="__main__":
    assert __debug__
    if len(sys.argv)==2:
        checkpoint(sys.argv[1])
    else:
        main()
