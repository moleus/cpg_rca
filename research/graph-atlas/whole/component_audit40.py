"""Public checks and representative edited methods for changed report-level decisions."""
from collections import defaultdict, Counter
import sys
from whole.fit_audit import table,indexed,save
from whole.state_audit40 import OUT,WAVES,RECENT,hit

PAIRS=(("soft","writers"),("soft","qualified"),("qualified","state"),("shifted","state"),("writers","state"))
N=(1,3,10)


def audit(wave):
    cases=indexed(table(OUT/(wave+"-paired.csv")))
    selected={k for k,r in cases.items() if any(hit(r,a,n)!=hit(r,b,n) for a,b in PAIRS for n in N)}
    file=OUT/(wave+"-components.csv")
    if not selected:
        assert not file.exists()
        return [],0
    edits={(r["issue"],r["id"]):r for r in table(OUT/(wave+"-edits.csv")) if r["issue"] in selected}
    rows=table(file)
    by_case=defaultdict(list)
    maximum={}
    for r in rows:
        k=r["issue"]
        edit=edits.pop((k,r["id"]))
        d={field:int(v) for field,v in r.items() if field!="issue"}
        assert min(d.values())>=0 and d["typed"] in (0,1)
        assert r["typed"]==edit["typed"] and r["credit"]==edit["credit"] and r["pairs"]==edit["witnesses"]
        assert d["root_pairs"]<=d["pairs"] and d["keys"]<=d["pairs"]
        assert abs(sum(d[field] for field in ("file","access","key"))-d["credit"])<=2
        assert d["root"]<=d["credit"]+1 and (d["root_pairs"] or not d["root"])
        assert max(d["credit"],d["shifted"])<=d["maximum"]==maximum.setdefault(k,d["maximum"])
        by_case[k].append((edit,r))
    assert not edits and by_case.keys()==selected
    result=[]
    for k in sorted(selected):
        case=cases[k]
        for a,b in PAIRS:
            for n in N:
                change=hit(case,b,n)-hit(case,a,n)
                if not change:
                    continue
                target,other=(b,a) if change>0 else (a,b)
                edit,r=min(by_case[k],key=lambda p:(int(p[0][target]),int(p[0][other]),int(p[0]["id"])))
                assert 0<int(edit[target])==int(case[target])<=n<int(case[other])<=int(edit[other])
                result.append(dict(wave=wave,baseline=a,model=b,cutoff=n,change=change,
                                   before=case[a],after=case[b],edit_before=edit[a],edit_after=edit[b],**r))
    return result,len(rows)


def main():
    all_rows=[]
    edits=0
    for wave in (*WAVES,RECENT):
        rows,n=audit(wave)
        all_rows.extend(rows)
        edits+=n
    save(OUT/"component-changes.csv",all_rows)
    print("verified",len({r["issue"] for r in all_rows}),"cases",edits,"edits",len(all_rows),"decisions")
    for n in N:
        rows=[r for r in all_rows if r["baseline"]=="shifted" and r["cutoff"]==n]
        print(n,Counter((r["wave"]==RECENT,r["change"],int(r["root_pairs"])>0) for r in rows))


if __name__=="__main__":
    assert __debug__ and len(sys.argv)==1
    main()
