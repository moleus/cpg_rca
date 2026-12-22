"""Public audit of member diagnostics against the two independent slot passes."""
from collections import Counter
import sys
from whole.fit_audit import ROOT,table,indexed,save

OUT=ROOT/"slots40-member"
SOURCE=ROOT/"slots40-lexical"


def main():
    ref=indexed([r for r in table(ROOT/"twentieth/graphs.csv") if r["view"]=="all"])
    positions=table(SOURCE/"exposures.csv")
    expected=Counter()
    for r in positions:
        if r["form"]=="member":
            expected[r["issue"],r["id"],r["op"]]+=int(r["n"])
    cases={key for key,mid,op in expected}
    assert {p.stem for p in (OUT/"details").glob("*.csv")}==cases
    total=Counter()
    independent=expected.copy()
    roots=[]
    seen=Counter()
    locations=[]
    for k in sorted(cases):
        rows=table(OUT/(k+".csv"))
        assert all(r["issue"]==k and r["digest"]==ref[k]["digest"] for r in rows)
        counts=Counter({r["counter"]:int(r["n"]) for r in rows})
        assert len(counts)==len(rows) and min(counts.values())>0
        old=Counter({r["counter"]:int(r["n"]) for r in table(ROOT/"slots40"/(k+".csv"))})
        for op in ("read","write"):
            for status in ("bound","unbound","absent"):
                assert sum(n for s,n in counts.items() if s.startswith(op+"_"+status+"_"))==old["slot_"+op+"_member_"+status]
        used=Counter()
        for row in table(OUT/"details"/(k+".csv")):
            assert row["issue"]==k and int(row["n"])>0
            name=row["op"]+"_absent_"+row["status"]
            used[name]+=int(row["n"])
            assert used[name]<=counts[name]
            expected[k,row["id"],row["op"]]-=int(row["n"])
            locations.append(row)
        for row in table(OUT/"first"/(k+".csv")):
            assert row["issue"]==k and int(row["n"])>0 and int(row["depth"])>=0
            assert row["status"] in ("declared","enclosingDeclared","importWithoutSource","noExactImport",
                                     "ambiguousImport","notIdentifier")
            independent[k,row["id"],row["op"]]-=int(row["n"])
            roots.append(row)
        total.update(counts)
        seen.update(used)
    assert not any(expected.values()) and not any(independent.values())
    save(OUT/"first.csv",roots)
    save(OUT/"exposures.csv",locations)
    save(OUT/"totals.csv",[dict(counter=name,n=total[name],gap_edits_positions=seen[name]) for name in sorted(total)])
    print("verified",len(cases),"snapshots",sum(seen.values()),"positions",dict(seen))


if __name__=="__main__":
    assert __debug__ and len(sys.argv)==1
    main()
