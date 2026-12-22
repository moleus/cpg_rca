"""Use identical recipient sets and, separately, fixed observation sets in rotated checks."""
import csv
from collections import defaultdict
from pathlib import Path
from whole.fit_audit import indexed,save,table,ROOT

HERE=ROOT/"anchors20"
SEALED=ROOT/"twentieth"
CHANNELS=("logs","headers","brackets","stack")
COUNTS="events matched ambiguous single known extra production_extra new_any_root new_production_root".split()


def audit():
    roots=indexed(table(SEALED/"root-counts.csv"))
    fixed=indexed([r for r in table(SEALED/"receipts.csv") if r["model"]=="registered"])
    inventory=indexed(table(HERE/"inventory.csv"))
    refs=indexed([r for r in table(SEALED/"graphs.csv") if r["view"]=="all"])
    assert inventory.keys()==roots.keys()==fixed.keys()==refs.keys() and len(roots)==39
    groups=defaultdict(list)
    for k in sorted(roots):
        groups[roots[k]["repo"]].append(k)
        assert inventory[k]["files"]==refs[k]["parsed"] and inventory[k]["methods"]==refs[k]["methods"]
        assert inventory[k]["order"]==fixed[k]["candidate_order"]
    assert sum(int(x["files"]) for x in inventory.values())==135937
    assert sum(int(x["methods"]) for x in inventory.values())==1556961
    rotated={a:b for keys in groups.values() if len(keys)>1 for a,b in zip(keys,keys[1:]+keys[:1])}
    inverse={b:a for a,b in rotated.items()}
    assert len(rotated)==len(inverse)==32
    empty={k for k,r in roots.items() if not int(r["logger"]) and not int(r["stack"])}
    assert len(empty)==17 and len(empty&rotated.keys())==10
    raw=table(HERE/"cases.csv")
    records={(r["issue"],r["observation"],r["channel"]):r for r in raw}
    assert len(records)==len(raw)==(39+32)*len(CHANNELS)
    for (a,b,c),r in records.items():
        assert int(r["same"])==(a==b) and (a==b or rotated[a]==b)
        assert r["events"]==records[b,b,c]["events"]
        assert int(r["single"])==int(r["known"])+int(r["extra"])
        assert int(r["new_production_root"])<=int(r["new_any_root"])<=int(r["extra"])
    summary=[]
    matched=[]
    for group,keys in (("all",roots.keys()),("rootless",empty),("rotatable",rotated.keys()),
                       ("rootless_rotatable",empty&rotated.keys())):
        modes=["aligned"]
        if group.endswith("rotatable"):
            modes.extend(["other_observation","other_snapshot"])
        for mode in modes:
            pairs=[(k,k) if mode=="aligned" else (k,rotated[k]) if mode=="other_observation" else (inverse[k],k)
                   for k in sorted(keys)]
            for c in CHANNELS+("any",):
                data=[(a,b,[records[a,b,ch] for ch in (CHANNELS if c=="any" else (c,))]) for a,b in pairs]
                # Method counts must not be added across channels.
                totals={col:sum(int(rs[0][col]) for a,b,rs in data) if c!="any" else "" for col in COUNTS}
                by_report={col+"_reports":sum(any(int(u[col]) for u in rs) for a,b,rs in data)
                           for col in ("single","known","new_any_root","new_production_root")}
                summary.append(dict(group=group,mode=mode,channel=c,reports=len(pairs),**totals,**by_report))
    for k in sorted(inverse):
        for c in CHANNELS:
            a=records[k,k,c]
            b=records[inverse[k],k,c]
            if not int(a["events"]):
                continue
            both=int(a["single"])>0 and int(b["single"])>0
            matched.append(dict(observation=k,alternative=inverse[k],channel=c,events=a["events"],
                                aligned=a["single"],other=b["single"],aligned_known=a["known"],other_known=b["known"],
                                same_nonempty=int(both and a["selected_sha"]==b["selected_sha"])))
    save(HERE/"summary.csv",summary)
    save(HERE/"rotated.csv",matched)
    print("verified all 39 snapshots and 32 rotations")


if __name__=="__main__":
    assert __debug__
    audit()
