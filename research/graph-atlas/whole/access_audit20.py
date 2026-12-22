"""Public consistency checks for origin counts. No symbols or excerpts are needed."""
from collections import Counter
import csv
from pathlib import Path
import sys
from whole.fit_audit import ROOT,indexed,table,save

OUT=ROOT/"access-origins"
VIEWS=("receiver","log")
BRIDGE=("reads","symbolsRead","symbols","writes","writerMethods","additional","addedEdits","addedNonRootEdits")


def collect(key,graph):
    rows=table(OUT/(key+".csv"))
    assert all(r["issue"]==key and r["digest"]==graph["digest"] for r in rows)
    d=Counter({r["counter"]:int(r["n"]) for r in rows})
    assert len(d)==len(rows) and all(v>=0 for v in d.values())
    def match(prefix,suffix=""):
        return sum(v for name,v in d.items() if name.startswith(prefix) and name.endswith(suffix))
    for k in ("parsed","varExtra_parameter","varUnbound_read","varUnbound_write"):
        assert d[k]==int(graph[k] or 0)
    assert match("extraParameter_")==match("parameterSite_")==d["varExtra_parameter"]
    assert d["varExtra_parameter"]+int(graph["varMapped_parameter"] or 0)==int(graph["decl_parameter"] or 0)
    assert d["varUnbound_read"]+d["varUnbound_write"]==int(graph["unboundAccess"] or 0)
    mapped=int(graph["varMapped_parameter"] or 0)
    assert mapped==int(graph["var_parameter_mapped"] or 0)
    assert mapped+int(graph["var_parameter_unbound"] or 0)==int(graph["var_parameter_syntax"] or 0)
    bound=sum(int(n or 0) for k,n in graph.items() if k.startswith("varAccess_"))
    assert bound==int(graph["boundAccess"] or 0)
    init=match("origin_write_initializer_")
    assert init==int(graph["unattributedInitializer"] or 0)
    for op in ("read","write"):
        handled=match("construct_"+op+"_")
        assert handled==match("touch_","_"+op+"s")
        assert handled+(init if op=="write" else 0)==d["varUnbound_"+op]==match("origin_"+op+"_")
    top=dict(issue=key,repo=graph["repo"],paths=d["parsed"],read=d["varUnbound_read"],write=d["varUnbound_write"],
             initializer=init,extra=d["varExtra_parameter"],parameters=int(graph["decl_parameter"] or 0),
             missing_source_parameter=int(graph["var_parameter_unbound"] or 0),
             array_length=match("construct_read_arrayLength_"),class_literal=match("construct_read_class_"),
             introduced=match("parameterSite_introducedMethod_"),fallback=match("parameterSite_fallback_"),
             symbols=match("touch_","_symbols"),same=match("touch_","_both_symbols"),
             cross=match("touch_","_cross_symbols"),cross_read=match("touch_","_cross_reads"),
             cross_write=match("touch_","_cross_writes"))
    for v in VIEWS:
        values={s:d["bridge_"+v+"_"+s] for s in BRIDGE}
        assert values["addedNonRootEdits"]<=values["addedEdits"]<=values["additional"]<=values["writerMethods"]<=values["writes"]
        assert values["symbols"]<=values["symbolsRead"]<=values["reads"]<=top["cross_read"]
        assert values["symbolsRead"]<=top["cross"] and values["writes"]<=top["cross_write"]
        if not int(graph["logs"] or 0) and (v=="log" or not int(graph["frameCalls"] or 0)):
            assert sum(values.values())==0
        top.update({v+"_"+s:n for s,n in values.items()})
    return top,d


def main(checkpoint):
    base=indexed([r for r in table(ROOT/"twentieth/graphs.csv") if r["view"]=="all"])
    assert len(base)==39
    detail,counts=[],[]
    for key,graph in sorted(base.items()):
        if checkpoint and not (OUT/(key+".csv")).exists():
            continue
        row,c=collect(key,graph)
        detail.append(row)
        counts.append(c)
    assert detail
    if not checkpoint:
        assert len(detail)==39
        total_counts=sum(counts,Counter())
        def total(k):return sum(int(g[k] or 0) for g in base.values())
        assert (total("boundAccess"),total("unboundAccess"))==(11224478,804704)
        assert (total("var_parameter_syntax"),total("varMapped_parameter"))==(1427149,1421462)
        assert total_counts["extraParameter_CONSTRUCTOR_METHOD_noEnd"]==12766
        assert total_counts["parameterSite_introducedMethod_start_noEnd"]==12766
        assert total_counts["construct_write_ordinary_FIELD_jdk"]==79407
        assert total_counts["touch_instance_jdk_cross_symbols"]==sum(r["cross"] for r in detail)==201
        save(OUT/"summary.csv",detail)
        totals=[]
        for group in ("all","without_netbeans","netbeans","with_roots","without_roots"):
            def member(r):
                g=base[r["issue"]]
                if group in ("without_netbeans","netbeans"):
                    return (r["repo"]=="netbeans")==(group=="netbeans")
                if group=="all":
                    return True
                return bool(int(g["logs"] or 0) or int(g["frameCalls"] or 0))==(group=="with_roots")
            sub=[r for r in detail if member(r)]
            total={k:sum(r[k] for r in sub) for k in list(detail[0])[2:]}
            if group=="all":
                assert [total[k] for k in ("paths","read","write","initializer","extra","parameters")]==[
                    135937,718866,85838,6431,12766,1434228]
            totals.append(dict(group=group,reports=len(sub),projects=len({r["repo"] for r in sub}),**total))
        save(OUT/"totals.csv",totals)
        save(OUT/"counters.csv",[dict(counter=name,total=sum(c[name] for c in counts),
                  reports=sum(c[name]>0 for c in counts),without_netbeans=sum(c[name] for c,r in zip(counts,detail)
                  if r["repo"]!="netbeans")) for name in sorted(set().union(*counts))])
    print("verified",len(detail),"graphs",*(str(k)+"="+str(sum(r[k] for r in detail)) for k in
            ("paths","read","write","initializer","extra","cross","receiver_additional","receiver_addedEdits")))


if __name__=="__main__":
    assert __debug__ and sys.argv[1:] in ([],["--checkpoint"])
    main(len(sys.argv)>1)
