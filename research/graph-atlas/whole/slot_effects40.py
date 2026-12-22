"""Measure case- and edit-level exposure to gaps. Do not equate exposure with harm."""
from collections import Counter
import sys
from whole.fit_audit import ROOT,table,indexed,save

OUT=ROOT/"slots40"


def metrics(rows):
    n=sum(int(r["edits"]) for r in rows)
    hit=sum(int(r["slotEdits"]) for r in rows)
    missed=sum(int(r["slotUnreachedEdits"]) for r in rows)
    affected=[r for r in rows if int(r["slotEdits"])]
    result=dict(snapshots=len(rows),with_edits=sum(int(r["edits"])>0 for r in rows),
                affected=len(affected),affected_projects=len({r["repo"] for r in affected}),
                edits=n,gap_edits=hit,unreached_gap_edits=missed,
                parameter_edits=sum(int(r["slotParameterEdits"]) for r in rows))
    for op in ("read","write"):
        total=sum(int(r[op+"_expected"]) for r in rows)
        assert total
        for field in ("absent","unbound"):
            count=sum(int(r[op+"_"+field]) for r in rows)
            result[op+"_"+field+"_fraction"]=format(count/total,".9f")
    if n:
        result["edit_fraction"]=format(hit/n,".9f")
    return result


def main():
    rows=table(OUT/"summary.csv")
    graph=indexed([r for r in table(ROOT/"twentieth/graphs.csv") if r["view"]=="all"])
    assert len(rows)==len(graph)==39
    roles=table(OUT/"impact.csv")
    labels=table(ROOT/"twentieth/evaluation/edits.csv")
    mapping=indexed([r for r in roles if r["kind"]=="Gap"])
    flags=Counter()
    for r in rows:
        k=r["issue"]
        d=mapping[k]
        assert graph[k]["repo"]==r["repo"]
        ids=[t for t in labels if t["issue"]==k]
        assert int(r["edits"])==len(ids) and int(r["slotEdits"])==int(d["Direct"])
        assert int(d["NotFound"])<=int(r["slotUnreachedEdits"])<=int(d["Direct"])-int(d["Root"])
        if not ids:
            continue
        positive=any(0<int(t["registered"])<=10 for t in ids)
        assert positive or int(d["Top10"])==0
        flags[(int(d["Direct"])>0,positive)]+=1
    projects=sorted({r["repo"] for r in rows})
    result=[dict(omitted=k,**metrics([r for r in rows if r["repo"]!=k])) for k in ["-",*projects]]
    save(OUT/"exclusions.csv",result)
    print("gap in edits / baseline Top 10",flags)
    for field in ("edit_fraction","read_absent_fraction","write_absent_fraction"):
        print(field,result[0][field],min(r[field] for r in result[1:]),max(r[field] for r in result[1:]))


if __name__=="__main__":
    assert __debug__ and len(sys.argv)==1
    main()
