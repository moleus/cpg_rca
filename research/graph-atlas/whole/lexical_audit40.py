"""Audit the separate scope-based diagnostic without project sources."""
from collections import Counter
import sys
from whole.fit_audit import ROOT,table,indexed,save

OUT=ROOT/"slots40-lexical"
BASE=ROOT/"slots40"
GROUPS=("All","Read","Write","Formal")


def check(ref,original,details):
    key=ref["issue"]
    raw=table(OUT/(key+".csv"))
    assert all(r["issue"]==key and r["digest"]==original["digest"] for r in raw)
    d=Counter({r["counter"]:int(r["n"]) for r in raw})
    assert len(d)==len(raw) and all(n>=0 for n in d.values())
    def match(prefix):
        return sum(n for k,n in d.items() if k.startswith(prefix))
    old={r["counter"]:int(r["n"]) for r in table(BASE/(key+".csv"))}
    assert d["lexicalCandidates"]==match("lexicalCandidate_")
    for group in GROUPS:
        assert d[group+"Edits"]<=min(d[group+"Methods"],int(ref["slotEdits"]))
        assert max(d[group+"Reached"],d[group+"Top10"])<=d[group+"Edits"]
    for field in ("Methods","Edits","Reached","Top10"):
        union=d["All"+field]
        assert max(d[g+field] for g in GROUPS)<=union<=d["Read"+field]+d["Write"+field]
    assert d["AllMethods"]<=min(int(ref["slotMethods"]),d["lexicalCandidates"])
    assert d["FormalMethods"]<=min(int(ref["slotParameterGaps"]),match("lexicalFormal_"))
    assert d["FormalEdits"]<=int(ref["slotParameterGapEdits"])
    for op in ("read","write"):
        prefix="slot_"+op+"_simple_"
        n=match("lexicalCandidate_"+op+"_")
        assert d["lexicalCheck_agree_"+op]+d["lexicalCheck_disagree_"+op]<=old.get(prefix+"bound",0)
        assert d["lexicalExternal_"+op]<=old.get(prefix+"unbound",0)
        assert d[op.title()+"Methods"]<=n
        assert d["lexicalFormal_"+op]<=n<=n+d["lexicalRejected_"+op]<=old.get(prefix+"absent",0)
    path=OUT/"details"/(key+".csv")
    if details or path.exists():
        locations=table(path)
        edited={r["id"]:r for r in table(ROOT/"twentieth/evaluation/edits.csv") if r["issue"]==key}
        for r in locations:
            assert r["issue"]==key and r["id"] in edited and int(r["n"])>0
            assert r["op"] in ("read","write") and r["form"] in ("simple","member")
            assert r["candidate"] in ("0","1") and (r["candidate"]=="0" or r["form"]=="simple")
            prefix="slot_"+r["op"]+"_"+r["form"]+"_"
            assert int(r["n"])<=min(old[prefix+"proof_"+r["status"]],old[prefix+"parent_"+r["parent"]])
        assert len({r["id"] for r in locations})==int(ref["slotEdits"])
        for group in ("All","Read","Write"):
            targets={r["id"] for r in locations if r["candidate"]=="1"
                     and (group=="All" or r["op"]==group.lower())}
            assert len(targets)==d[group+"Edits"]
            assert sum(0<int(edited[i]["registered"])<=10 for i in targets)==d[group+"Top10"]
            assert sum(0<int(edited[i]["deep_receiver"])<=24 for i in targets)==d[group+"Reached"]
        for op in ("read","write"):
            assert len({r["id"] for r in locations if r["op"]==op})==old["slot"+op.title()+"GapEdits"]
    return d


def main(checkpoint):
    base=indexed([r for r in table(ROOT/"twentieth/graphs.csv") if r["view"]=="all"])
    refs=indexed(table(BASE/"summary.csv"))
    assert base.keys()==refs.keys() and len(base)==39
    eligible={k for k,r in refs.items() if int(r["slotEdits"]) or int(r["slotParameterEdits"])}
    seen={p.stem for p in OUT.glob("*.csv") if p.stem not in ("summary","totals","exposures")}
    assert seen<=eligible and (checkpoint or seen==eligible)
    data={k:check(refs[k],base[k],not checkpoint) for k in sorted(seen)}
    total=sum(data.values(),Counter())
    print("verified",len(seen),"of",len(eligible),"eligible",*(k+"="+str(total[k]) for k in
          ("lexicalCandidates","AllMethods","AllEdits","FormalEdits","lexicalCheck_disagree_read","lexicalCheck_disagree_write")))
    if checkpoint:
        return
    exposures=[]
    for k in sorted(seen):
        edits={r["id"]:r for r in table(ROOT/"twentieth/evaluation/edits.csv") if r["issue"]==k}
        for row in table(OUT/"details"/(k+".csv")):
            edit=edits[row["id"]]
            exposures.append({**row,**{x:edit[x] for x in ("role","deep_receiver","registered")}})
    save(OUT/"exposures.csv",exposures)
    names=sorted(set().union(*(d.keys() for d in data.values())))
    save(OUT/"summary.csv",[dict(issue=k,**{name:d[name] for name in names}) for k,d in data.items()])
    save(OUT/"totals.csv",[dict(counter=name,n=total[name],reports=sum(d[name]>0 for d in data.values()))
                           for name in names])


if __name__=="__main__":
    assert __debug__ and sys.argv[1:] in ([],["--checkpoint"])
    main(len(sys.argv)>1)
