"""Reconcile both views against the public inventory and print totals by scope."""
import csv
from collections import Counter
from pathlib import Path

ROOT=Path("whole/results/twentieth")


def load(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def cases(path,key="issue"):
    rows=load(path)
    out={r[key]:r for r in rows}
    assert len(out)==len(rows)
    return out


def count(row,name):
    return int(row.get(name) or 0)


def summarize(records):
    total=Counter()
    for graph in records:
        for field in ("parsed methods boundMethods nodes edges syntax diagnostics sourceInvocations siteSource "
                      "siteOther siteUncertain unvisitedSites boundAccess unboundAccess varSyntax varMapped_local "
                      "varMapped_parameter varMapped_instance varMapped_static varUnbound_read varUnbound_write "
                      "anchors stack logMethods frameMethods lines extra_unique extra_ambiguous extra_absent logs "
                      "frameCalls extra_deep_bothcall_roots extra_deep_receiver_roots").split():
            total[field]+=count(graph,field)
        for action in ("read","write"):
            total[action]+=sum(count(graph,"varAccess_"+s+"_"+action) for s in ("local","parameter","instance","static"))
        for field in ("logMethods","frameMethods","logs","frameCalls","extra_unique","extra_deep_receiver_roots",
                      "extra_deep_bothcall_roots","syntax","unboundAccess"):
            total["with_"+field]+=int(count(graph,field)>0)
        total["with_method"]+=int(bool(count(graph,"logMethods") or count(graph,"frameMethods")))
        total["without_anchor"]+=int(not count(graph,"anchors") and not count(graph,"stack"))
    assert total["boundAccess"]==total["read"]+total["write"]
    assert total["unboundAccess"]==total["varUnbound_read"]+total["varUnbound_write"]
    assert total["lines"]==sum(total["extra_"+x] for x in ("unique","absent","ambiguous"))
    assert total["sourceInvocations"]==sum(total[x] for x in ("siteSource","siteOther","siteUncertain","unvisitedSites"))
    return dict(n=len(records),projects=len({r["repo"] for r in records}),**total)


def run():
    assert __debug__
    inventory=cases(Path("results/twentieth-inventory.csv"))
    files=cases(ROOT/"file-graph.csv")
    roots=cases(ROOT/"root-counts.csv")
    families=cases(Path("results/twentieth-families.csv"),"repo")
    assert len(families)==43 and len(inventory)==39 and inventory.keys()==files.keys()==roots.keys()
    raw=load(ROOT/"graphs.csv")
    graph={(g["issue"],g["view"]):g for g in raw}
    assert len(raw)==len(graph)==78
    for k,i in inventory.items():
        f=files[k]
        for name,value in i.items():
            if name not in ("nodes","edges","inventory","manifest"):
                assert value==f[name]
        assert int(f["nodes"])==int(i["nodes"])+1
        assert int(f["edges"])==int(i["edges"])+int(i["java"])
        p,a=graph[k,"prior"],graph[k,"all"]
        for g in (p,a):
            assert f["cpg"]==g["digest"] and f["methods"]==g["methods"]
            assert i["manifest"]==g["manifest"] and i["java"]==g["parsed"]
            assert all(i[c]==g[c] for c in ("parent","repo"))
        assert a["anchors"]==roots[k]["logger"] and a["stack"]==roots[k]["stack"] and a["lines"]==roots[k]["frames"]
        assert int(p["anchors"])==min(int(a["anchors"]),6) and int(p["stack"])==min(int(a["stack"]),10) and p["lines"]=="0"
    summary=[]
    for view in ("prior","all"):
        data=[graph[k,view] for k in inventory]
        groups={"all":data,"audited":[r for r in data if int(families[r["repo"]]["audited_separate"])],
                "related":[r for r in data if not int(families[r["repo"]]["audited_separate"])],
                "without_netbeans":[r for r in data if r["repo"]!="netbeans"]}
        for name,rows in groups.items():
            summary.append(dict(view=view,group=name,**summarize(rows)))
    assert summary[0]["parsed"]==summary[4]["parsed"]==135937
    assert summary[1]["n"]==summary[5]["n"]==28
    with (ROOT/"coverage.csv").open("w") as f:
        w=csv.DictWriter(f,fieldnames=summary[0],lineterminator="\n")
        w.writeheader()
        w.writerows(summary)


if __name__=="__main__":
    run()
