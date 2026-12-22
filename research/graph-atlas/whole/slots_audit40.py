"""Public checks on the coverage probe. Does not read descriptions or source trees."""
from collections import Counter
import sys
from whole.fit_audit import ROOT,table,indexed,save

OUT=ROOT/"slots40"
OPS=["read_simple","read_member","write_simple","write_member"]
LABELS=["Gap","Parameter","Recovered","Wrapper","ReadGap","WriteGap"]


def check(g,gold):
    key=g["issue"]
    rows=table(OUT/(key+".csv"))
    assert all(r["issue"]==key and r["digest"]==g["digest"] for r in rows)
    d=Counter({r["counter"]:int(r["n"]) for r in rows})
    assert len(d)==len(rows) and all(v>=0 for v in d.values())
    def match(prefix):
        return sum(n for k,n in d.items() if k.startswith(prefix))
    def n(k):
        return int(g[k] or 0)
    assert d["parsed"]==n("parsed")
    assert d["varUnbound_read"]==n("varUnbound_read") and d["varUnbound_write"]==n("varUnbound_write")
    assert match("slotParameter_")==n("var_parameter_unbound")
    total=Counter()
    for op in OPS:
        prefix="slot_"+op+"_"
        get=lambda k:d[prefix+k]
        assert get("bound")+get("unbound")+get("absent")==get("expected")
        assert get("wrapperBound")<=get("bound") and get("wrapperUnbound")<=get("unbound")
        for kind in ("cause_","scope_","parent_","proof_"):
            assert match(prefix+kind)==get("absent")
        assert get("proof_source")==match(prefix+"confirmed_")
        for field in ("expected","bound","unbound","absent","proof_source","wrapperBound","wrapperUnbound"):
            total[op.split("_")[0]+"_"+field]+=get(field)
    assert match("slotSource_")==d["slotRecovered"]==total["read_proof_source"]+total["write_proof_source"]
    assert d["slotRecoveredMethods"]<=min(d["slotRecovered"],d["slotMethods"])
    assert d["slotReadGapMethods"]<=d["slotMethods"]<=d["slotReadGapMethods"]+d["slotWriteGapMethods"]
    assert d["slotWriteGapMethods"]<=d["slotMethods"]
    assert d["slotMethods"]<=n("methods") and d["slotParameterMethods"]<=n("var_parameter_unbound")
    assert d["slotParameterGaps"]<=min(d["slotParameterMethods"],d["slotMethods"])
    assert d["slotBothMethods"]<=min(d["slotInitializerMethods"],d["slotMethods"])
    assert d["slotParameterRecovered"]<=min(d["slotParameterGaps"],d["slotRecoveredMethods"])
    assert d["slotParameterRecoveredEdits"]<=min(d["slotParameterGapEdits"],d["slotRecoveredEdits"])
    assert d["slotParameterGapEdits"]<=min(d["slotParameterEdits"],d["slotEdits"])
    for kind in LABELS:
        prefix="slotImpact"+kind
        stem="slot"+("" if kind=="Gap" else kind)
        direct=d[prefix+"Direct"]
        assert direct==d[stem+"Edits"]<=min(len(gold),d[stem+"Methods"])
        for col,cond in (("Root",lambda r:r["role"]!="0"),
                         ("Reached",lambda r:0<int(r["deep_receiver"])<=24),
                         ("Top10",lambda r:0<int(r["registered"])<=10),
                         ("NotFound",lambda r:r["role"]=="0" and not 0<int(r["deep_receiver"])<=24
                          and int(r["registered"])>10)):
            assert d[prefix+col]<=min(direct,sum(map(cond,gold)))
    fields="slotMethods slotReadGapMethods slotWriteGapMethods slotBothMethods slotWrapperMethods slotRecovered slotRecoveredMethods slotEdits slotUnreachedEdits slotRecoveredEdits slotParameterMethods slotParameterGaps slotParameterEdits slotParameterGapEdits slotParameterRecovered slotParameterRecoveredEdits".split()
    info=dict(issue=key,repo=g["repo"],paths=n("parsed"),methods=n("methods"),edits=len(gold),
              parameters=n("var_parameter_syntax"),unmapped_parameters=n("var_parameter_unbound"),
              **total,**{k:d[k] for k in fields})
    for k in ("LAMBDA_EXPRESSION","CATCH","METHOD"):
        info["parameter_"+k]=d["slotParameter_"+k]
    return info,d


def main(checkpoint):
    base=indexed([r for r in table(ROOT/"twentieth/graphs.csv") if r["view"]=="all"])
    assert len(base)==39
    gold=table(ROOT/"twentieth/evaluation/edits.csv")
    data=[]
    for key,g in sorted(base.items()):
        if checkpoint and not (OUT/(key+".csv")).is_file():
            continue
        data.append(check(g,[r for r in gold if r["issue"]==key]))
    assert data
    summary=[]
    for label in ("all","netbeans","other","with_root","without_root"):
        def include(row):
            if label=="all":
                return True
            if label in ("netbeans","other"):
                return (row["repo"]=="netbeans")==(label=="netbeans")
            g=base[row["issue"]]
            return bool(int(g["logs"] or 0) or int(g["frameCalls"] or 0))==(label=="with_root")
        part=[r for r,d in data if include(r)]
        total={k:sum(r[k] for r in part) for k in list(data[0][0])[2:]}
        summary.append(dict(group=label,n=len(part),projects=len({r["repo"] for r in part}),**total))
    a=summary[0]
    print("verified",len(data),"digests",*(k+"="+str(a[k]) for k in
            ("paths","read_absent","write_absent","slotRecovered","slotEdits","unmapped_parameters","slotParameterEdits")))
    if checkpoint:
        return
    assert [a[k] for k in ("n","projects","paths","methods","edits","parameters","unmapped_parameters")]==[
        39,16,135937,1556961,111,1427149,5687]
    save(OUT/"summary.csv",[r for r,d in data])
    save(OUT/"totals.csv",summary)
    keys=sorted(set().union(*(d.keys() for r,d in data)))
    save(OUT/"counters.csv",[dict(counter=k,n=sum(d[k] for r,d in data),
         reports=sum(d[k]>0 for r,d in data),without_netbeans=sum(d[k] for r,d in data if r["repo"]!="netbeans")) for k in keys])
    save(OUT/"impact.csv",[dict(issue=r["issue"],kind=kind,**{k:d["slotImpact"+kind+k]
         for k in ("Direct","Root","Reached","Top10","NotFound")}) for r,d in data for kind in LABELS])


if __name__=="__main__":
    assert __debug__ and sys.argv[1:] in ([],["--checkpoint"])
    main(len(sys.argv)>1)
