"""Post-hoc identity check when the aggregate hash covers just one new method."""
from collections import defaultdict
from hashlib import sha256
import csv
import lzma
from pathlib import Path
import sys
from whole.fit_audit import ROOT,save,table


def verify(methods):
    src=ROOT/"twentieth"
    out=ROOT/"anchors20"
    ref=[line.split()[0] for line in (src/"export.sha256").read_text().splitlines()
         if line.endswith("/methods.tsv.xz")]
    assert ref==[sha256(methods.read_bytes()).hexdigest()]
    direct=defaultdict(set)
    for edit in table(src/"evaluation/edits.csv"):
        direct[edit["issue"]].add(edit["id"])
    found=defaultdict(set)
    selected=[r for r in table(out/"cases.csv") if r["single"]==r["new_any_root"]==r["same"]=="1"]
    keys={r["issue"] for r in selected}
    with lzma.open(methods,"rt") as f:
        header=next(f).rstrip("\n").split("\t")
        assert header[:3]==["issue","id","method"]
        n=0
        for line in f:
            k,i,name,_=line.split("\t",3)
            n+=1
            if k in keys and i in direct[k]:
                assert i not in found[k]
                found[k].add(i)
                found[k,"hash"].add(sha256((name+"\n").encode()).hexdigest())
    assert n==1556961 and all(found[k]==direct[k] for k in keys)
    rows=[]
    for r in selected:
        k=r["issue"]
        rows.append(dict(issue=k,channel=r["channel"],production=r["new_production_root"],
                         direct=len(found[k]),matches_direct=int(r["selected_sha"] in found[k,"hash"])))
    save(out/"singletons.csv",rows)
    print("verified",len(rows),"singletons against all direct labels")


if __name__=="__main__":
    assert __debug__ and len(sys.argv)==2
    verify(Path(sys.argv[1]))
